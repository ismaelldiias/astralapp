from database.db import db

location_collection = db["location"]


def get_all_locations():
    locations = list(location_collection.find().sort("place", 1))

    for location in locations:
        location["_id"] = str(location["_id"])

    return locations


def upsert_location(place):
    """
    Salva a localização usando o nome formatado como chave.
    Se rodar o bulk duas vezes com a mesma cidade, atualiza em vez de duplicar.
    """
    document = location_collection.find_one_and_update(
        {"place": place["place"]},
        {
            "$set": {
                "type": place["type"],
                "place": place["place"],
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "timezone": place["timezone"],
            }
        },
        upsert=True,
        return_document=True,  # pymongo: ReturnDocument.AFTER == True
    )

    return str(document["_id"])
