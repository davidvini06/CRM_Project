from pydantic import BaseModel, ConfigDict


class PermissionResponse(BaseModel):
    resource: str
    can_read: bool
    can_create: bool
    can_update: bool
    can_delete: bool
    model_config = ConfigDict(from_attributes=True)
