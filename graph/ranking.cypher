MATCH (a:GraphCRMDemo:Account {scope: $scope})
RETURN a.id AS id,
       COUNT { (:GraphCRMDemo:Person)-[:ASSOCIATED_WITH {scope: $scope}]->(a) } AS people,
       COUNT { (:GraphCRMDemo:Event)-[:OBSERVED_AT {scope: $scope}]->(a) } AS events
ORDER BY a.score DESC, a.name ASC, a.id ASC
