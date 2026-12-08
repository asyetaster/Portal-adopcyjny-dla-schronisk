-- M8: wsparcie finansowe zwierzęcia jest domyślnie włączone od publikacji karty
-- (PublishAnimalProfileCommand ustawia donations_enabled = 1). Kierownik może je
-- wyłączyć dla danego zwierzęcia. Przycisk wpłaty i tak pokazuje się tylko,
-- gdy placówka ma włączone wpłaty (donation_settings.enabled = 1).
-- Tu: włączenie dla kart opublikowanych przed tą zmianą.
UPDATE animals
SET donations_enabled = 1
WHERE status IN ('Available', 'AdoptionInProgress');
