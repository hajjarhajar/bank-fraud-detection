CREATE SCHEMA IF NOT EXISTS core;

CREATE TABLE IF NOT EXISTS core.clients (
    id UUID PRIMARY KEY,
    prenom TEXT NOT NULL,
    nom TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    date_naissance DATE NOT NULL,
    cree_le TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS core.comptes (
    id UUID PRIMARY KEY,
    client_id UUID NOT NULL UNIQUE REFERENCES core.clients(id),
    numero_compte TEXT NOT NULL UNIQUE,
    devise CHAR(3) NOT NULL DEFAULT 'EUR',
    solde NUMERIC(18, 2) NOT NULL CHECK (solde >= 0),
    cree_le TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS core.cartes (
    id UUID PRIMARY KEY,
    compte_id UUID NOT NULL REFERENCES core.comptes(id) ON DELETE CASCADE,
    quatre_derniers CHAR(4) NOT NULL,
    reseau TEXT NOT NULL,
    expire_le DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS core.appareils (
    id UUID PRIMARY KEY,
    empreinte TEXT NOT NULL UNIQUE,
    cree_le TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS core.adresses_ip (
    id UUID PRIMARY KEY,
    adresse INET NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS core.virements (
    id UUID PRIMARY KEY,
    compte_source UUID NOT NULL REFERENCES core.comptes(id),
    compte_destination UUID NOT NULL REFERENCES core.comptes(id),
    montant NUMERIC(18, 2) NOT NULL CHECK (montant > 0),
    ts TIMESTAMPTZ NOT NULL,
    reference_txn TEXT NOT NULL UNIQUE,
    appareil_id UUID NOT NULL REFERENCES core.appareils(id),
    ip INET NOT NULL,
    CHECK (compte_source <> compte_destination)
);

CREATE INDEX IF NOT EXISTS virements_source_ts_idx
    ON core.virements (compte_source, ts);
CREATE INDEX IF NOT EXISTS virements_destination_ts_idx
    ON core.virements (compte_destination, ts);

CREATE TABLE IF NOT EXISTS core.fraude_ground_truth (
    id UUID PRIMARY KEY,
    scenario TEXT NOT NULL CHECK (
        scenario IN ('cycle_blanchiment', 'mules_appareil_ip', 'chaine_rapide')
    ),
    cible_type TEXT NOT NULL CHECK (cible_type IN ('compte', 'virement')),
    cible_id UUID NOT NULL,
    UNIQUE (scenario, cible_type, cible_id)
);

CREATE OR REPLACE FUNCTION core.sp_effectuer_virement(
    p_source UUID,
    p_dest UUID,
    p_montant NUMERIC,
    p_appareil_id UUID,
    p_ip INET,
    p_ref TEXT
)
RETURNS UUID
LANGUAGE plpgsql
AS $$
DECLARE
    v_tx_id UUID;
    v_solde NUMERIC(18, 2);
    v_compte_id UUID;
    v_compte_count INTEGER;
BEGIN
    IF p_source IS NULL OR p_dest IS NULL OR p_source = p_dest THEN
        RAISE EXCEPTION 'Les comptes source et destination doivent être distincts et renseignés'
            USING ERRCODE = '22023';
    END IF;
    IF p_montant IS NULL OR p_montant <= 0 THEN
        RAISE EXCEPTION 'Le montant doit être strictement positif'
            USING ERRCODE = '22023';
    END IF;
    IF p_montant <> round(p_montant, 2) THEN
        RAISE EXCEPTION 'Le montant doit être exprimé au centime'
            USING ERRCODE = '22023';
    END IF;
    IF p_appareil_id IS NULL OR p_ip IS NULL OR p_ref IS NULL OR btrim(p_ref) = '' THEN
        RAISE EXCEPTION 'Appareil, adresse IP et référence sont obligatoires'
            USING ERRCODE = '22023';
    END IF;

    PERFORM pg_advisory_xact_lock(hashtextextended(p_ref, 0));

    SELECT id INTO v_tx_id
    FROM core.virements
    WHERE reference_txn = p_ref;
    IF FOUND THEN
        RETURN v_tx_id;
    END IF;

    SELECT count(*) INTO v_compte_count
    FROM core.comptes
    WHERE id IN (p_source, p_dest);
    IF v_compte_count <> 2 THEN
        RAISE EXCEPTION 'Compte source ou destination introuvable'
            USING ERRCODE = '23503';
    END IF;

    FOR v_compte_id IN
        SELECT id
        FROM core.comptes
        WHERE id IN (p_source, p_dest)
        ORDER BY id
        FOR UPDATE
    LOOP
        NULL;
    END LOOP;

    SELECT id INTO v_tx_id
    FROM core.virements
    WHERE reference_txn = p_ref;
    IF FOUND THEN
        RETURN v_tx_id;
    END IF;

    SELECT solde INTO v_solde
    FROM core.comptes
    WHERE id = p_source;
    IF v_solde < p_montant THEN
        RAISE EXCEPTION 'Solde insuffisant pour le compte %', p_source
            USING ERRCODE = '23514';
    END IF;

    INSERT INTO core.virements (
        id, compte_source, compte_destination, montant, ts,
        reference_txn, appareil_id, ip
    )
    VALUES (
        gen_random_uuid(), p_source, p_dest, p_montant, clock_timestamp(),
        p_ref, p_appareil_id, p_ip
    )
    ON CONFLICT (reference_txn) DO NOTHING
    RETURNING id INTO v_tx_id;

    IF v_tx_id IS NULL THEN
        SELECT id INTO v_tx_id
        FROM core.virements
        WHERE reference_txn = p_ref;
        RETURN v_tx_id;
    END IF;

    UPDATE core.comptes
    SET solde = solde - p_montant
    WHERE id = p_source;

    UPDATE core.comptes
    SET solde = solde + p_montant
    WHERE id = p_dest;

    RETURN v_tx_id;
END;
$$;
