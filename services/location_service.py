import os
import time

from dotenv import load_dotenv
from geopy.geocoders import Nominatim
from timezonefinder import TimezoneFinder

from models.location_model import upsert_location

load_dotenv()

USER_AGENT = os.getenv("NOMINATIM_USER")

# Instanciar uma vez só: o TimezoneFinder carrega dados pesados na criação
_tf = TimezoneFinder()


def get_tzname_info(lat, lon):
    return _tf.timezone_at(lat=lat, lng=lon) or None


def get_location(data):
    geolocator = Nominatim(user_agent=USER_AGENT, timeout=5)
    results = geolocator.geocode(
        data["place"],
        exactly_one=False,
        addressdetails=True,
        language="pt",
        limit=1,
        featuretype="city",
    )

    places = []

    if not results:
        return places

    for i, r in enumerate(results, start=1):
        addr = r.raw["address"]

        # Primeiro campo do endereço
        tipo_localidade, nome_localidade = next(iter(addr.items()))

        cidade_principal = (
            addr.get("city")
            or addr.get("town")
            or addr.get("village")
            or addr.get("municipality")
        )

        estado = (
            addr.get("state")
            or addr.get("state_district")
            or addr.get("county")
            or "Estado desconhecido"
        )
        pais = addr.get("country") or "País desconhecido"

        if (
            tipo_localidade != "city"
            and cidade_principal
            and cidade_principal != nome_localidade
        ):
            place_format = f"{nome_localidade}, {cidade_principal}, {estado}, {pais}"
        else:
            place_format = f"{nome_localidade}, {estado}, {pais}"

        places.append({
            "id": i,
            "type": tipo_localidade,
            "place": place_format,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "timezone": get_tzname_info(r.latitude, r.longitude),
        })

    return places


def process_locations(places_array):
    """
    Recebe um array de strings, busca cada localização, salva no MongoDB
    e aguarda 3 segundos entre as buscas (limite do Nominatim).
    """
    results = []
    last_index = len(places_array) - 1

    for index, place in enumerate(places_array):
        try:
            locations = get_location({"place": place})

            if locations:
                document_ids = [upsert_location(loc) for loc in locations]
                results.append({
                    "place": place,
                    "status": "success",
                    "document_ids": document_ids,
                })
            else:
                results.append({"place": place, "status": "not_found"})

        except Exception as e:
            results.append({
                "place": place,
                "status": "error",
                "error": str(e),
            })

        if index < last_index:
            time.sleep(3)

    return results
