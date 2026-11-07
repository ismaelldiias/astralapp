from prompts.astrology_extractor import SYSTEM_PROMPT
from youtube_transcript_api import (
    YouTubeTranscriptApi,
    CouldNotRetrieveTranscript,
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
    InvalidVideoId,
)
from dotenv import load_dotenv
from groq import (
    Groq,
    RateLimitError,
    APIStatusError,
    APIConnectionError,
    APITimeoutError,
)
from collections import deque
import os
import re
import json
import time
import logging

load_dotenv()

logger = logging.getLogger(__name__)

API_KEY = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("GROQ_MODEL")

client = Groq(api_key=API_KEY)

# ---------------------------------------------------------------------------
# Configuração de limites (plano on_demand do Groq: 8000 tokens por minuto)
# ---------------------------------------------------------------------------
TPM_LIMIT = 8000            # limite de tokens/min do plano
MAX_OUTPUT_TOKENS = 2000    # teto da resposta (conta no "Requested" do Groq)
CHARS_PER_TOKEN = 3         # estimativa conservadora para português
PROMPT_TOKENS = len(SYSTEM_PROMPT) // CHARS_PER_TOKEN

MAX_CHUNK_CHARS = 5000      # tamanho de cada parte enviada à IA
CHUNK_OVERLAP_CHARS = 300   # sobreposição para não cortar frases no meio
MAX_CHUNKS = 8              # acima disso, recusa (evita requisições de minutos)

# histórico de uso de tokens na última janela de 60s: (timestamp, tokens)
_usage_log: deque = deque()


class AIServiceError(Exception):
    """Erro de negócio com mensagem já amigável (pt-BR) e status HTTP."""

    def __init__(self, message: str, status_code: int = 500, code: str = "ai_error"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


# ---------------------------------------------------------------------------
# Texto / transcrição
# ---------------------------------------------------------------------------
def clean_text(text: str) -> str:
    text = text.replace("\n", " ")
    text = text.replace("\xa0", " ")

    return re.sub(r"\s+", " ", text).strip()


def get_transcript(video_id: str):

    try:
        ytt_api = YouTubeTranscriptApi()

        transcript = ytt_api.fetch(
            video_id,
            languages=["pt-BR", "pt", "en"]
        )

    except InvalidVideoId:
        raise AIServiceError("O link/ID do vídeo é inválido.", 400, "invalid_video")
    except VideoUnavailable:
        raise AIServiceError("Este vídeo está indisponível ou é privado.", 404, "video_unavailable")
    except TranscriptsDisabled:
        raise AIServiceError("Este vídeo tem as legendas desativadas.", 404, "transcript_disabled")
    except NoTranscriptFound:
        raise AIServiceError(
            "Não encontramos legenda em português ou inglês para este vídeo.",
            404,
            "transcript_not_found",
        )
    except CouldNotRetrieveTranscript:
        logger.exception("Falha ao obter transcrição do vídeo %s", video_id)
        raise AIServiceError(
            "Não foi possível obter a transcrição do vídeo agora. Tente novamente em instantes.",
            503,
            "transcript_unavailable",
        )
    except Exception:
        logger.exception("Erro inesperado ao buscar transcrição do vídeo %s", video_id)
        raise AIServiceError(
            "Erro ao buscar a transcrição do vídeo.", 503, "transcript_error"
        )

    full_text = " ".join(
        clean_text(snippet.text)
        for snippet in transcript
    ).strip()

    if not full_text:
        raise AIServiceError(
            "A transcrição deste vídeo está vazia.", 404, "transcript_empty"
        )

    return full_text


def split_text(text: str, max_chars: int = MAX_CHUNK_CHARS, overlap: int = CHUNK_OVERLAP_CHARS):
    """Quebra o texto em partes de até max_chars, cortando em espaços
    e com pequena sobreposição entre as partes."""
    if len(text) <= max_chars:
        return [text]

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + max_chars, len(text))

        if end < len(text):
            space = text.rfind(" ", start + max_chars // 2, end)
            if space != -1:
                end = space

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = max(end - overlap, start + 1)

        # evita começar no meio de uma palavra
        next_space = text.find(" ", start)
        if next_space != -1 and next_space < end:
            start = next_space + 1

    return chunks


# ---------------------------------------------------------------------------
# Controle de taxa (TPM) e chamada ao modelo
# ---------------------------------------------------------------------------
def _wait_for_budget(needed: int):
    """Espera, se preciso, até caber `needed` tokens na janela de 60s."""
    while True:
        now = time.monotonic()

        while _usage_log and now - _usage_log[0][0] >= 60:
            _usage_log.popleft()

        used = sum(tokens for _, tokens in _usage_log)

        if not _usage_log or used + needed <= TPM_LIMIT:
            return

        wait = 60 - (now - _usage_log[0][0]) + 0.5
        time.sleep(max(0.5, min(wait, 60)))


def _retry_after(error) -> float:
    try:
        return min(float(error.response.headers.get("retry-after", 20)), 60) + 1
    except Exception:
        return 20


def generate_categories(full_text: str, depth: int = 0):
    """Envia UMA parte do texto à IA e retorna a lista de códigos."""

    needed = PROMPT_TOKENS + len(full_text) // CHARS_PER_TOKEN + MAX_OUTPUT_TOKENS

    extra = {}
    if "gpt-oss" in (MODEL or ""):
        # modelo de raciocínio: menos "pensamento" = menos tokens gastos
        extra["extra_body"] = {"reasoning_effort": "low"}

    response = None

    for attempt in range(3):
        _wait_for_budget(needed)

        try:
            response = client.chat.completions.create(
                model=MODEL,
                temperature=0,
                max_completion_tokens=MAX_OUTPUT_TOKENS,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": full_text},
                ],
                response_format={"type": "json_object"},
                **extra,
            )
            break

        except RateLimitError as e:
            if attempt == 2:
                logger.warning("Rate limit do Groq persistente: %s", e)
                raise AIServiceError(
                    "A IA está com muitas requisições no momento. Aguarde cerca de 1 minuto e tente novamente.",
                    429,
                    "ai_rate_limited",
                )
            time.sleep(_retry_after(e))

        except APIStatusError as e:
            # 413 = requisição maior que o limite: divide ao meio e tenta de novo
            if e.status_code == 413:
                if depth < 3 and len(full_text) > 1000:
                    mid = full_text.rfind(" ", 0, len(full_text) // 2)
                    if mid <= 0:
                        mid = len(full_text) // 2
                    return (
                        generate_categories(full_text[:mid], depth + 1)
                        + generate_categories(full_text[mid:], depth + 1)
                    )
                raise AIServiceError(
                    "O conteúdo é grande demais para ser analisado.", 413, "too_large"
                )

            logger.exception("Erro da API do Groq (status %s)", e.status_code)
            raise AIServiceError(
                "O serviço de IA falhou ao processar o conteúdo. Tente novamente.",
                502,
                "ai_failed",
            )

        except (APITimeoutError, APIConnectionError):
            logger.exception("Falha de conexão com o Groq")
            raise AIServiceError(
                "Não foi possível conectar ao serviço de IA. Tente novamente.",
                503,
                "ai_unavailable",
            )

    # registra o consumo real para o controle de TPM
    try:
        used_tokens = response.usage.total_tokens
    except Exception:
        used_tokens = needed
    _usage_log.append((time.monotonic(), used_tokens))

    content = response.choices[0].message.content
    logger.debug("Resposta do modelo: %s", content)

    try:
        results = json.loads(content)["results"]
        if not isinstance(results, list):
            raise ValueError("results não é uma lista")
    except (TypeError, ValueError, KeyError):
        logger.error("Resposta inválida da IA: %r", content)
        raise AIServiceError(
            "A IA retornou uma resposta inválida. Tente novamente.",
            502,
            "ai_invalid_response",
        )

    return [r for r in results if isinstance(r, str)]


def categorize_text(full_text: str):
    """Quebra em partes se for grande, processa uma a uma e junta sem duplicar."""

    if not full_text:
        raise AIServiceError("O texto está vazio.", 400, "empty_text")

    chunks = split_text(full_text)

    if len(chunks) > MAX_CHUNKS:
        raise AIServiceError(
            "O conteúdo é muito longo para ser analisado de uma vez. Tente um vídeo ou texto menor.",
            413,
            "too_long",
        )

    results = []
    seen = set()

    for chunk in chunks:
        for code in generate_categories(chunk):
            if code not in seen:
                seen.add(code)
                results.append(code)

    return results


# ---------------------------------------------------------------------------
# Fluxos (inalterados): texto -> IA  |  link -> transcrição -> IA
# ---------------------------------------------------------------------------
def process_text(content: str):

    full_text = clean_text(content)

    return {
        "categories": categorize_text(full_text)
    }


def process_youtube_video(video_id: str):

    full_text = get_transcript(video_id)

    return {
        "categories": categorize_text(full_text)
    }