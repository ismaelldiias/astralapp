import cloudinary.uploader
from storage import cloudinary_config


def upload_image(file, folder="astralapp"):

    result = cloudinary.uploader.upload(
        file,
        folder=folder
    )

    return {
        "url": result["secure_url"],
        "public_id": result["public_id"]
    }
    
def delete_image(public_id):
    result = cloudinary.uploader.destroy(public_id)
    return result
    