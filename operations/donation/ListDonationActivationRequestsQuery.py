from sqlalchemy.engine import Connection

from operations.pagination import paginate


class ListDonationActivationRequestsQuery:
    """Admin: placówki ze skonfigurowanymi wpłatami; najpierw czekające na włączenie."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, page: int = 1, limit: int = 20) -> dict:
        return paginate(
            self.connection,
            count_sql="SELECT COUNT(*) FROM donation_settings",
            items_sql="""
                SELECT
                    ds.shelter_id, ds.recipient_name, ds.provider_recipient_id,
                    ds.min_amount, ds.max_amount, ds.enabled, ds.enabled_at,
                    ds.disabled_reason, ds.disabled_at, ds.updated_at, ds.terms_version,
                    s.name AS shelter_name, s.status AS shelter_status
                FROM donation_settings ds
                JOIN shelters s ON s.id = ds.shelter_id
                ORDER BY ds.enabled, ds.updated_at DESC, ds.shelter_id
            """,
            page=page,
            limit=limit,
        )
