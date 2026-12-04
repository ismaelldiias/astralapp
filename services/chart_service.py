import os
import json
from kerykeion import AstrologicalSubjectFactory, ChartDataFactory, AspectsFactory


custom_aspects = [
    {"name": "conjunction", "orb": 10},
    {"name": "opposition", "orb": 10},
    {"name": "trine", "orb": 10},
    {"name": "square", "orb": 10},
    {"name": "sextile", "orb": 6},
    {"name": "semi-sextile", "orb": 3},
    {"name": "quincunx", "orb": 3},
    {"name": "semi-square", "orb": 3},
    {"name": "sesquiquadrate", "orb": 3},
    {"name": "quintile", "orb": 2},
    {"name": "biquintile", "orb": 2},
    
]

myPoints = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "True_North_Lunar_Node", "Chiron", "Ascendant", "Medium_Coeli"]
myPointsWhenUnknownTime = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "True_North_Lunar_Node", "Chiron"]

def build_chart_response(subject, aspects, data, dst_status):
    result = extract_planets(
        subject,
        aspects,
        data["local"],
        data["unknownTime"],
        data["typePlace"]
    )
    
    #categories = categorize_astrological_data(result,data["unknownTime"])
    #print(categories)
    result["categories"] = categorize_astrological_data(result,data["unknownTime"])
    result["dst_status"] = dst_status
    return result

def astrological_point_to_number(house_name: str) -> int:

    mapping = {

        # Major Bodies
        "Sun": 1,
        "Moon": 2,
        "Mercury": 3,
        "Venus": 4,
        "Mars": 5,
        "Jupiter": 6,
        "Saturn": 7,
        "Uranus": 8,
        "Neptune": 9,
        "Pluto": 10,

        # Lunar Nodes & Lilith
        "Mean_North_Lunar_Node": 11,
        "True_North_Lunar_Node": 12,
        "Mean_South_Lunar_Node": 13,
        "True_South_Lunar_Node": 14,
        "Mean_Lilith": 15,
        "True_Lilith": 16,

        # Angles
        "Ascendant": 17,
        "Medium_Coeli": 18,
        "Descendant": 19,
        "Imum_Coeli": 20,
        "Vertex": 21,
        "Anti_Vertex": 22,

        # Asteroids & Centaurs
        "Chiron": 23,
        "Ceres": 24,
        "Pallas": 25,
        "Juno": 26,
        "Vesta": 27,
        "Pholus": 28,
    }

    return mapping.get(house_name, None)

def house_name_to_number(house_name: str) -> int:

    mapping = {
        "First_House": 1,
        "Second_House": 2,
        "Third_House": 3,
        "Fourth_House": 4,
        "Fifth_House": 5,
        "Sixth_House": 6,
        "Seventh_House": 7,
        "Eighth_House": 8,
        "Ninth_House": 9,
        "Tenth_House": 10,
        "Eleventh_House": 11,
        "Twelfth_House": 12
    }
    
    return mapping.get(house_name, None)
    
def aspect_to_number(aspect_degrees: int) -> int | None:
    """
    Mapeia os aspectos para códigos de 01 a 11,
    seguindo a ordem de custom_aspects.
    """
    mapping = {
        0: 1,      # Conjunction
        180: 2,    # Opposition
        120: 3,    # Trine
        90: 4,     # Square
        60: 5,     # Sextile
        72: 6,     # Quintile
        30: 7,     # Semi-sextile
        45: 8,     # Semi-square
        135: 9,    # Sesquiquadrate
        144: 10,   # Biquintile
        150: 11,   # Quincunx
    }

    return mapping.get(aspect_degrees)

def format_planet(planet):
    
    return {
        "sign_num": planet.sign_num,
        "abs_pos": planet.abs_pos,
        "house": house_name_to_number(planet.house),
        "retrograde": planet.retrograde
    }
    
def format_house(house):
    
    return {        
        "sign_num": house.sign_num,
        "abs_pos": house.abs_pos,
    }
    
def format_aspect(aspect):
    
    return {
        "p1": astrological_point_to_number(aspect.p1_name),
        "p2": astrological_point_to_number(aspect.p2_name),
        "orbit": aspect.orbit,
        "aspect": aspect.aspect_degrees,
		"aspect_movement": aspect.aspect_movement
    }
    
def format_information(information, local, unknownTime, typePlace):
    
    return {
        "nickname": information.name,
        "lng": information.lng,
        "lat": information.lat,
        "tz_str": information.tz_str,
        "local": local,
		"iso_formatted_local_datetime": information.iso_formatted_local_datetime,
        "iso_formatted_utc_datetime": information.iso_formatted_utc_datetime,
        "day_of_week": information.day_of_week,
        "zodiac_type": information.zodiac_type,
		"houses_system_name": information.houses_system_name,
        "unknownTime": unknownTime,
        "typePlace": typePlace
    }
    
def extract_planets(subject, aspects, local, unknownTime, typePlace):
    
    formatted_aspects = []
    for aspect in aspects.aspects:
        formatted_aspects.append(format_aspect(aspect))

    return {
        
        #"chartInformation": format_information(subject._model, local),
        "chartInformation": format_information(subject, local, unknownTime, typePlace),
        "astrologicalPoints": {
            "sun": format_planet(subject.sun),
            "moon": format_planet(subject.moon),
            "mercury": format_planet(subject.mercury),
            "venus": format_planet(subject.venus),
            "mars": format_planet(subject.mars),
            "jupiter": format_planet(subject.jupiter),
            "saturn": format_planet(subject.saturn),
            "uranus": format_planet(subject.uranus),
            "neptune": format_planet(subject.neptune),
            "pluto": format_planet(subject.pluto),
            
            # Additional points
            "true_node": format_planet(subject.true_north_lunar_node),
            "chiron": format_planet(subject.chiron),
            #"mean_lilith": format_planet(subject.mean_lilith),
        },
        "houses": {
            # Houses
            "1": format_house(subject.first_house),
            "2": format_house(subject.second_house),
            "3": format_house(subject.third_house),
            "4": format_house(subject.fourth_house),
            "5": format_house(subject.fifth_house),
            "6": format_house(subject.sixth_house),
            "7": format_house(subject.seventh_house),
            "8": format_house(subject.eighth_house),
            "9": format_house(subject.ninth_house),
            "10": format_house(subject.tenth_house),
            "11": format_house(subject.eleventh_house),
            "12": format_house(subject.twelfth_house),
        },
        "aspects": formatted_aspects
        
    }


def calculate_chart(data):

    unknownTime = data["unknownTime"]
    dst_status = "none"
    
    try:
    
        #subject = AstrologicalSubject(data["name"], data["year"], data["month"], data["day"], data["hour"], data["minute"], lng=data["lng"], lat=data["lat"], tz_str=data["tz_str"],online= False)
        
        subject = AstrologicalSubjectFactory.from_birth_data(data["nickname"], data["year"], data["month"], data["day"], data["hour"], data["minute"], lng=data["lng"], lat=data["lat"], tz_str=data["tz_str"],online= False)
        
        #Os aspectos recebem o mapa, consideram os orbes de custom_aspects e desconsidera AC/MC se o horário de nascimento for desconhecido
        aspects = AspectsFactory.single_chart_aspects(
            subject,
            active_aspects=custom_aspects,
            active_points=myPoints if not unknownTime else myPointsWhenUnknownTime
        )

        #Tratamento do Nodo Norte
        aspects.aspects = list(filter(
            lambda a: (
                "True_North_Lunar_Node" not in (a.p1_name, a.p2_name)
                or a.orbit <= 1.0
            ),
            aspects.aspects
        ))
        
        #return extract_planets(subject, aspects, data["local"], unknownTime, data["typePlace"])
        return build_chart_response(subject, aspects, data, dst_status)
        

    except Exception as e:
        
        msg = str(e)

        # Entrada do DST (hora inexistente)
        if "Non-existent time error" in msg:
            print("ATTENTION: Clock time was skipped over by shifting time meridian to the east. Unchanged clock assumed")
            dst_status = "nonexistent_time"

            subject = AstrologicalSubjectFactory.from_birth_data(data["nickname"], data["year"], data["month"], data["day"], data["hour"], data["minute"], lng=data["lng"], lat=data["lat"], tz_str=data["tz_str"],online= False, is_dst= False)
            
            #Os aspectos recebem o mapa, consideram os orbes de custom_aspects e desconsidera AC/MC se o horário de nascimento for desconhecido
            aspects = AspectsFactory.single_chart_aspects(
                subject,
                active_aspects=custom_aspects,
                active_points=myPoints if not unknownTime else myPointsWhenUnknownTime
            )

            #Tratamento do Nodo Norte
            aspects.aspects = list(filter(
                lambda a: (
                    "True_North_Lunar_Node" not in (a.p1_name, a.p2_name)
                    or a.orbit <= 1.0
                ),
                aspects.aspects
            ))
            
            return build_chart_response(subject, aspects, data, dst_status)

        # Saída do DST (hora repetida)
        elif "Ambiguous time error" in msg:
            print("ATTENTION: Same hour occurs twice, could be daylight time or standard time")
            dst_status = "ambiguous_time"

            subject = AstrologicalSubjectFactory.from_birth_data(data["nickname"], data["year"], data["month"], data["day"], data["hour"], data["minute"], lng=data["lng"], lat=data["lat"], tz_str=data["tz_str"],online= False, is_dst= True)
            
            #Os aspectos recebem o mapa, consideram os orbes de custom_aspects e desconsidera AC/MC se o horário de nascimento for desconhecido
            aspects = AspectsFactory.single_chart_aspects(
                subject,
                active_aspects=custom_aspects,
                active_points=myPoints if not unknownTime else myPointsWhenUnknownTime
            )

            #Tratamento do Nodo Norte
            aspects.aspects = list(filter(
                lambda a: (
                    "True_North_Lunar_Node" not in (a.p1_name, a.p2_name)
                    or a.orbit <= 1.0
                ),
                aspects.aspects
            ))
            
            return build_chart_response(subject, aspects, data, dst_status)

        else:
            raise


# Verificar mudança do DST e outras coisas
# https://chatgpt.com/share/6a86ec6b-0bb8-83ea-9502-e8ebc6c5d41e 

#Mas há um detalhe: seus tratamentos de DST estão usando AstrologicalSubject antigo e chamando extract_planets(subject) sem local/aspects, o que pode gerar outro erro


def categorize_astrological_data(
    chart_data: dict,
    unknownTime: bool = False
) -> list[str]:
    """
    Gera categorias no formato padrão:
    PLXXSGXXCSXX
    APXXPLXXPLXX
    CSXXSGXX

    Quando unknownTime=True:
    PLXXSGXX
    APXXPLXXPLXX
    """

    categories = set()

    point_names = {
        "sun": "Sun",
        "moon": "Moon",
        "mercury": "Mercury",
        "venus": "Venus",
        "mars": "Mars",
        "jupiter": "Jupiter",
        "saturn": "Saturn",
        "uranus": "Uranus",
        "neptune": "Neptune",
        "pluto": "Pluto",
        "true_node": "True_North_Lunar_Node",
        "chiron": "Chiron",
        #"mean_lilith": "Mean_Lilith",
    }

    # 1. Categorias de ponto astrológico + signo [+ casa].
    for point_key, point in chart_data.get(
        "astrologicalPoints", {}
    ).items():

        point_name = point_names.get(point_key)

        if point_name is None:
            continue

        point_number = astrological_point_to_number(point_name)
        sign_num = point.get("sign_num")

        if point_number is None or sign_num is None:
            continue

        sign_number = sign_num + 1

        if unknownTime:
            # Sem horário conhecido: ponto + signo.
            categories.add(
                f"PL{point_number:02d}"
                f"SG{sign_number:02d}"
            )
        else:
            # Com horário conhecido: ponto + signo + casa.
            house_num = point.get("house")

            if house_num is None:
                continue

            categories.add(
                f"PL{point_number:02d}"
                f"SG{sign_number:02d}"
                f"CS{house_num:02d}"
            )

    # 2. Categorias de aspecto + ponto 1 + ponto 2.
    for aspect in chart_data.get("aspects", []):

        aspect_number = aspect_to_number(aspect.get("aspect"))
        p1 = aspect.get("p1")
        p2 = aspect.get("p2")

        if (
            aspect_number is None
            or p1 is None
            or p2 is None
        ):
            continue

        categories.add(
            f"AP{aspect_number:02d}"
            f"PL{p1:02d}"
            f"PL{p2:02d}"
        )

    # 3. Categorias de casa + signo.
    # Não gerar quando o horário é desconhecido.
    if not unknownTime:
        for house_key, house in chart_data.get(
            "houses", {}
        ).items():

            house_number = int(house_key)
            sign_num = house.get("sign_num")

            if sign_num is None:
                continue

            sign_number = sign_num + 1

            categories.add(
                f"CS{house_number:02d}"
                f"SG{sign_number:02d}"
            )

    # Retorna uma lista sem duplicatas e em ordem.
    return sorted(categories)