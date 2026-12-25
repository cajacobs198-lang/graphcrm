UNWIND $accounts AS item
MERGE (a:GraphCRMDemo:Account {scope: $scope, key: 'account:' + item.id})
SET a.id = item.id, a.name = item.name, a.industry = item.industry,
    a.owner = item.owner, a.stage = item.stage, a.score = item.score, a.revision = $revision

FOREACH (contact IN item.people |
  MERGE (p:GraphCRMDemo:Person {scope: $scope, key: 'person:' + contact.id})
  SET p.id = contact.id, p.name = contact.name, p.title = contact.title,
      p.permission = contact.permission, p.requested = contact.requested, p.revision = $revision
  MERGE (p)-[link:ASSOCIATED_WITH {scope: $scope}]->(a)
  SET link.status = contact.link, link.confidence = contact.confidence,
      link.source = contact.source, link.revision = $revision
)

WITH item, a
UNWIND item.events AS activity
MERGE (e:GraphCRMDemo:Event {scope: $scope, key: 'event:' + activity.id})
SET e.id = activity.id, e.kind = activity.kind, e.at = datetime(activity.at),
    e.source = activity.source, e.revision = $revision
MERGE (e)-[obs:OBSERVED_AT {scope: $scope}]->(a)
SET obs.revision = $revision

// Anonymous observations have no Person edge.
WITH e, activity
WHERE activity.person_id IS NOT NULL
MATCH (person:GraphCRMDemo:Person {scope: $scope, key: 'person:' + activity.person_id})
MERGE (person)-[action:PERFORMED {scope: $scope}]->(e)
SET action.revision = $revision
