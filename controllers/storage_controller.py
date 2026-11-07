from services.cloudinary_service import upload_image, delete_image

ALLOWED_EXTENSIONS = {
    "jpg",
    "jpeg",
    "png",
    "webp"
}

ALLOWED_MIMETYPES = {
    "image/jpeg",
    "image/png",
    "image/webp"
}

MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB

def upload_images_controller(files):

    if not files:
        raise ValueError("Nenhuma imagem foi enviada.")

    results = []

    for file in files:

        item = {
            "filename": file.filename,
            "success": False
        }

        try:
            
            # -------------------------
            # Validação do nome/extensão
            # -------------------------

            filename = file.filename or ""

            if "." not in filename:
                raise ValueError("Arquivo sem extensão.")

            extension = filename.rsplit(".", 1)[1].lower()

            if extension not in ALLOWED_EXTENSIONS:
                raise ValueError(
                    "Formato de imagem não permitido."
                )
                
            # -------------------------
            # Validação do MIME type
            # -------------------------

            if file.mimetype not in ALLOWED_MIMETYPES:
                raise ValueError(
                    "Tipo de imagem não permitido."
                )

            # -------------------------
            # Validação do tamanho
            # -------------------------

            file.seek(0, 2)
            file_size = file.tell()
            file.seek(0)

            if file_size > MAX_IMAGE_SIZE:
                raise ValueError(
                    "A imagem não pode ter mais de 5 MB."
                )
            
            # -------------------------
            # Upload
            # -------------------------
            
            result = upload_image(file)

            item.update({
                "success": True,
                "url": result["url"],
                "public_id": result["public_id"]
            })

        except ValueError as e:

            item["error"] = str(e)

        except Exception as e:

            print(f"Erro ao enviar {file.filename}: {e}")

            item["error"] = "Não foi possível enviar a imagem."

        results.append(item)

    return results
    
def delete_images_controller(public_ids):
    if not public_ids:
        raise ValueError("Nenhuma imagem foi informada.")

    if not isinstance(public_ids, list):
        raise ValueError("O campo 'public_ids' deve ser uma lista.")

    results = []

    for public_id in public_ids:

        item = {
            "public_id": public_id,
            "success": False
        }
        
        if not isinstance(public_id, str) or not public_id.startswith("astralapp/"):
            item["status"] = "error"
            item["error"] = "Identificador de imagem inválido."
            results.append(item)
            continue

        try:
            result = delete_image(public_id)

            cloudinary_result = result.get("result")

            if cloudinary_result == "ok":
                item["success"] = True
                item["status"] = "deleted"

            elif cloudinary_result == "not found":
                item["success"] = True
                item["status"] = "not_found"

            else:
                item["status"] = "error"
                item["error"] = "Não foi possível excluir a imagem."

        except Exception as e:
            print(f"Erro ao excluir {public_id}: {e}")

            item["status"] = "error"
            item["error"] = "Erro ao tentar excluir a imagem."

        results.append(item)

    all_success = all(item["success"] for item in results)

    return {
        "success": all_success,
        "images": results
    }