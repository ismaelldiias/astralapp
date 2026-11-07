import re
from datetime import datetime

from models import group_model, product_model
from services.common import ServiceError, format_date, parse_date, to_object_id

REQUIRED_TEXT_FIELDS = {
    "type": "o tipo",
    "title": "o título",
    "description": "a descrição",
    "link_thumbnail": "a imagem",
    "buttonText": "o texto do botão",
    "buttonLink": "o link do botão",
}

PUBLIC_FIELDS = [
    "type",
    "title",
    "description",
    "link_thumbnail",
    "priceText",
    "buttonText",
    "buttonLink",
]

URL_REGEX = re.compile(r"^https?://\S+$", re.IGNORECASE)


# ---- serialização ---------------------------------------------------------

def _serialize_public(product):
    data = {"_id": str(product["_id"])}
    for field in PUBLIC_FIELDS:
        value = product.get(field)
        if value not in (None, ""):
            data[field] = value
    return data


def _serialize_admin(product):
    data = _serialize_public(product)
    data["groups"] = [str(g) for g in (product.get("groups") or [])]
    data["start_date"] = format_date(product.get("start_date"))
    data["end_date"] = format_date(product.get("end_date"))
    data["is_active"] = product_model.is_active(product)
    return data


# ---- validação ------------------------------------------------------------

def _build_document(data):
    """Valida o corpo e devolve (campos_para_set, campos_para_unset)."""
    if not isinstance(data, dict):
        raise ServiceError("Corpo da requisição inválido.", 400)

    doc = {}
    unset = []

    for field, label in REQUIRED_TEXT_FIELDS.items():
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ServiceError(f"Informe {label} do produto.", 400)
        doc[field] = value.strip()

    if not URL_REGEX.match(doc["buttonLink"]):
        raise ServiceError(
            "Informe um link válido, começando com https:// ou http://.", 400
        )

    # priceText (opcional)
    price = data.get("priceText")
    if price is not None and not isinstance(price, str):
        raise ServiceError("Preço inválido.", 400)
    if price and price.strip():
        doc["priceText"] = price.strip()
    else:
        unset.append("priceText")

    # groups (opcional): lista de ids de grupo e/ou "public". Vazio = público.
    groups = data.get("groups", [])
    if groups is None:
        groups = []
    if not isinstance(groups, list) or not all(isinstance(g, str) for g in groups):
        raise ServiceError("Lista de grupos inválida.", 400)

    groups = list(dict.fromkeys(g.strip() for g in groups if g.strip()))
    group_ids = [g for g in groups if g != "public"]

    if group_ids:
        found = group_model.existing_ids(group_ids)
        if any(g not in found for g in group_ids):
            raise ServiceError("Um ou mais grupos informados não existem.", 400)

    doc["groups"] = groups

    # período de disponibilidade (opcional, cada ponta é independente)
    start = parse_date(data.get("start_date"), "start_date")
    end = parse_date(data.get("end_date"), "end_date", end_of_day=True)

    if start and end and start > end:
        raise ServiceError("A data de início deve ser anterior à data de fim.", 400)

    for field, value in (("start_date", start), ("end_date", end)):
        if value:
            doc[field] = value
        else:
            unset.append(field)

    return doc, unset


# ---- público --------------------------------------------------------------

def get_visible_products(user_id):
    user_oid = to_object_id(user_id, "usuário")
    user_groups = group_model.find_user_groups(user_oid)

    if user_groups is None:
        raise ServiceError("Usuário não encontrado", 404)

    products = product_model.find_visible_by_groups(user_groups)
    return [_serialize_public(p) for p in products]


# ---- admin ----------------------------------------------------------------

def get_all_products():
    return [_serialize_admin(p) for p in product_model.find_all()]


def get_product(product_id):
    product = product_model.find_by_id(to_object_id(product_id, "produto"))
    if not product:
        raise ServiceError("Produto não encontrado.", 404)
    return _serialize_admin(product)


def create_product(data):
    doc, _unset = _build_document(data)

    now = datetime.utcnow()
    doc["created_at"] = now
    doc["updated_at"] = now

    inserted_id = product_model.insert(doc)
    return _serialize_admin({**doc, "_id": inserted_id})


def update_product(product_id, data):
    product_oid = to_object_id(product_id, "produto")
    doc, unset = _build_document(data)
    doc["updated_at"] = datetime.utcnow()

    if not product_model.update(product_oid, doc, unset):
        raise ServiceError("Produto não encontrado.", 404)

    return get_product(product_id)


def delete_product(product_id):
    product_oid = to_object_id(product_id, "produto")

    if not product_model.delete(product_oid):
        raise ServiceError("Produto não encontrado.", 404)

    return {"message": "Produto removido com sucesso."}