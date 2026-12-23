// query: cycle_blanchiment
// Paramètres: $since, $until (Neo4j datetime), $path_limit (entier).
MATCH (a:Compte)-[r1:VIRE]->(b:Compte)-[r2:VIRE]->(c:Compte)-[r3:VIRE]->(a)
WHERE r1.ts >= $since AND r1.ts <= $until
  AND r2.ts >= r1.ts AND r2.ts <= $until
  AND r3.ts >= r2.ts AND r3.ts <= $until
  AND a <> b AND b <> c AND a <> c
RETURN [a.id, b.id, c.id] AS account_ids,
       [r1.tx_id, r2.tx_id, r3.tx_id] AS tx_ids
LIMIT $path_limit;

// query: mules_appareil_ip
// Paramètres: $limit (entier).
MATCH (a:Compte)-[:UTILISE_APPAREIL|UTILISE_IP]->(x)
      <-[:UTILISE_APPAREIL|UTILISE_IP]-(b:Compte)
WHERE a.id < b.id AND (x:Appareil OR x:IP)
WITH x.id AS shared_resource_id, collect(DISTINCT a.id) + collect(DISTINCT b.id) AS raw_ids
WITH shared_resource_id,
     reduce(acc = [], id IN raw_ids | CASE WHEN id IN acc THEN acc ELSE acc + id END) AS account_ids
WHERE size(account_ids) > 1
RETURN shared_resource_id, account_ids
LIMIT $limit;

// query: chaine_rapide
// Paramètres: $since, $until (Neo4j datetime), $max_gap_seconds, $path_limit.
MATCH (a:Compte)-[r1:VIRE]->(b:Compte)-[r2:VIRE]->(c:Compte)
WHERE r1.ts >= $since AND r1.ts <= $until
  AND r2.ts >= r1.ts AND r2.ts <= $until
  AND duration.between(r1.ts, r2.ts).seconds <= $max_gap_seconds
  AND a <> b AND b <> c
RETURN [a.id, b.id, c.id] AS account_ids,
       [r1.tx_id, r2.tx_id] AS tx_ids
LIMIT $path_limit;