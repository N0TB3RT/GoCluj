from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class CategoryName(StrEnum):
    PARTY = "Party"
    FESTIVAL = "Festival"
    FAIR_EXPO = "Târg / Expoziție"
    TECH_MEETUPS = "Tech & Meetups"
    LOCAL_EVENT = "Eveniment Local"
    CULTURE = "Cultură"
    SPORT = "Sport"
    OTHER = "Altele"


CATEGORY_NAMES = tuple(category.value for category in CategoryName)


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: CategoryName
