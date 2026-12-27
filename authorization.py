from models import User, Warehouse


def can_access_warehouse(user: User, warehouse: Warehouse) -> bool:

    if user.role == "global_manager":
        return (
            user.country_id is None
            and user.warehouse_id is None
        )

    if user.role == "country_manager":
        return (
            user.country_id is not None
            and user.warehouse_id is None
            and user.country_id == warehouse.country_id
        )

    if user.role == "warehouse_manager":
        return (
            user.country_id is not None
            and user.warehouse_id is not None
            and user.country_id == warehouse.country_id
            and user.warehouse_id == warehouse.id
        )

    return False