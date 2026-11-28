-- Zmiana adresu e-mail z potwierdzeniem przez link wysłany na nowy adres.
-- W bazie trzymamy tylko skrót SHA-256 tokenu; sam token jest wyłącznie w linku.
-- Użytkownik ma najwyżej jedną niepotwierdzoną prośbę (nowa zastępuje starą).
CREATE TABLE email_change_requests (
    id            INTEGER PRIMARY KEY,
    user_id       INTEGER NOT NULL REFERENCES users (id),
    new_email     TEXT    NOT NULL COLLATE NOCASE
                          CHECK (length(new_email) BETWEEN 3 AND 254),
    token_hash    TEXT    NOT NULL UNIQUE,
    created_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    expires_at    TEXT    NOT NULL,
    confirmed_at  TEXT
);

CREATE INDEX ix_email_change_requests_user
    ON email_change_requests (user_id);
