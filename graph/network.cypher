// All parameters come from a validated contact projection. No addresses, names or notes.
UNWIND $people AS row
MERGE (p:GraphCRMNetwork:Contact {scope:$scope, id:row.id})
SET p.degree = row.degree, p.blocked = row.blocked, p.review = row.review
FOREACH (employer IN row.employers |
  MERGE (org:GraphCRMNetwork:Employer {scope:$scope, id:employer})
  MERGE (p)-[:WORKS_FOR {scope:$scope}]->(org))
FOREACH (other IN row.knows |
  MERGE (q:GraphCRMNetwork:Contact {scope:$scope, id:other})
  MERGE (p)-[:KNOWS {scope:$scope}]->(q))
FOREACH (lane IN row.tracks |
  MERGE (track:GraphCRMNetwork:Track {scope:$scope, id:lane.id})
  SET track.lane = lane.kind, track.stage = lane.stage
  MERGE (p)-[:HAS_TRACK {scope:$scope}]->(track))
RETURN count(p)
