from typing import Literal

from pydantic import BaseModel, ConfigDict


class DisasterReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado_verificacion: Literal["verificado", "rechazado"]
