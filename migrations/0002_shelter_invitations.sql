-- Zaproszenie do personelu placówki dla osoby bez konta w portalu.
-- Link z mailem prowadzi do rejestracji; po założeniu konta osoba trafia
-- do shelter_employees. W bazie trzymamy tylko skrót SHA-256 tokenu.
-- Na dany adres w danej placówce jest najwyżej jedno otwarte zaproszenie
-- (ponowne zaproszenie zastępuje poprzednie).
CREATE TABLE shelter_invitations (
    id           INTEGER PRIMARY KEY,
    shelter_id   INTEGER NOT NULL REFERENCES shelters (id) ON DELETE CASCADE,
    email        TEXT    NOT NULL COLLATE NOCASE
                         CHECK (length(email) BETWEEN 3 AND 254),
    is_manager   INTEGER NOT NULL DEFAULT 0 CHECK (is_manager IN (0, 1)),
    invited_by   INTEGER NOT NULL REFERENCES users (id),
    token_hash   TEXT    NOT NULL UNIQUE,
    created_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    expires_at   TEXT    NOT NULL,
    accepted_at  TEXT,
    accepted_by  INTEGER REFERENCES users (id),
    revoked_at   TEXT,

    CHECK ((accepted_at IS NULL) = (accepted_by IS NULL))
);

CREATE UNIQUE INDEX ux_shelter_invitations_open
    ON shelter_invitations (shelter_id, email)
    WHERE accepted_at IS NULL AND revoked_at IS NULL;

CREATE INDEX ix_shelter_invitations_email
    ON shelter_invitations (email);
