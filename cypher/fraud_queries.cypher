
// query: cycle_blanchiment
// Cycles de 3 à 6 virements, chronologiques, sur 40 secondes maximum.

// Cycle de 3 virements
MATCH (a:Compte)-[r1:VIRE]->(b:Compte)
WHERE r1.ts >= $since AND r1.ts <= $until
MATCH (b)-[r2:VIRE]->(c:Compte)
WHERE r2.ts >= r1.ts
  AND r2.ts <= r1.ts + duration({seconds: 40})
MATCH (c)-[r3:VIRE]->(a)
WHERE r3.ts >= r2.ts
  AND r3.ts <= r1.ts + duration({seconds: 40})
  AND r3.ts <= $until
  AND a <> b AND a <> c AND b <> c
RETURN [a.id, b.id, c.id] AS account_ids,
       [r1.tx_id, r2.tx_id, r3.tx_id] AS tx_ids

UNION ALL

// Cycle de 4 virements
MATCH (a:Compte)-[r1:VIRE]->(b:Compte)
WHERE r1.ts >= $since AND r1.ts <= $until
MATCH (b)-[r2:VIRE]->(c:Compte)
WHERE r2.ts >= r1.ts
  AND r2.ts <= r1.ts + duration({seconds: 40})
MATCH (c)-[r3:VIRE]->(d:Compte)
WHERE r3.ts >= r2.ts
  AND r3.ts <= r1.ts + duration({seconds: 40})
MATCH (d)-[r4:VIRE]->(a)
WHERE r4.ts >= r3.ts
  AND r4.ts <= r1.ts + duration({seconds: 40})
  AND r4.ts <= $until
  AND a <> b AND a <> c AND a <> d
  AND b <> c AND b <> d AND c <> d
RETURN [a.id, b.id, c.id, d.id] AS account_ids,
       [r1.tx_id, r2.tx_id, r3.tx_id, r4.tx_id] AS tx_ids

UNION ALL

// Cycle de 5 virements
MATCH (a:Compte)-[r1:VIRE]->(b:Compte)
WHERE r1.ts >= $since AND r1.ts <= $until
MATCH (b)-[r2:VIRE]->(c:Compte)
WHERE r2.ts >= r1.ts
  AND r2.ts <= r1.ts + duration({seconds: 40})
MATCH (c)-[r3:VIRE]->(d:Compte)
WHERE r3.ts >= r2.ts
  AND r3.ts <= r1.ts + duration({seconds: 40})
MATCH (d)-[r4:VIRE]->(e:Compte)
WHERE r4.ts >= r3.ts
  AND r4.ts <= r1.ts + duration({seconds: 40})
MATCH (e)-[r5:VIRE]->(a)
WHERE r5.ts >= r4.ts
  AND r5.ts <= r1.ts + duration({seconds: 40})
  AND r5.ts <= $until
  AND a <> b AND a <> c AND a <> d AND a <> e
  AND b <> c AND b <> d AND b <> e
  AND c <> d AND c <> e AND d <> e
RETURN [a.id, b.id, c.id, d.id, e.id] AS account_ids,
       [r1.tx_id, r2.tx_id, r3.tx_id, r4.tx_id, r5.tx_id] AS tx_ids

UNION ALL

// Cycle de 6 virements
MATCH (a:Compte)-[r1:VIRE]->(b:Compte)
WHERE r1.ts >= $since AND r1.ts <= $until
MATCH (b)-[r2:VIRE]->(c:Compte)
WHERE r2.ts >= r1.ts
  AND r2.ts <= r1.ts + duration({seconds: 40})
MATCH (c)-[r3:VIRE]->(d:Compte)
WHERE r3.ts >= r2.ts
  AND r3.ts <= r1.ts + duration({seconds: 40})
MATCH (d)-[r4:VIRE]->(e:Compte)
WHERE r4.ts >= r3.ts
  AND r4.ts <= r1.ts + duration({seconds: 40})
MATCH (e)-[r5:VIRE]->(f:Compte)
WHERE r5.ts >= r4.ts
  AND r5.ts <= r1.ts + duration({seconds: 40})
MATCH (f)-[r6:VIRE]->(a)
WHERE r6.ts >= r5.ts
  AND r6.ts <= r1.ts + duration({seconds: 40})
  AND r6.ts <= $until
  AND a <> b AND a <> c AND a <> d AND a <> e AND a <> f
  AND b <> c AND b <> d AND b <> e AND b <> f
  AND c <> d AND c <> e AND c <> f
  AND d <> e AND d <> f AND e <> f
RETURN [a.id, b.id, c.id, d.id, e.id, f.id] AS account_ids,
       [r1.tx_id, r2.tx_id, r3.tx_id, r4.tx_id, r5.tx_id, r6.tx_id] AS tx_ids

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
  AND duration.inSeconds(r1.ts, r2.ts).seconds <= $max_gap_seconds
  AND a <> b AND b <> c
RETURN [a.id, b.id, c.id] AS account_ids,
       [r1.tx_id, r2.tx_id] AS tx_ids
LIMIT $path_limit;