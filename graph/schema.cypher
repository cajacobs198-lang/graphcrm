CREATE CONSTRAINT graphcrm_demo_key IF NOT EXISTS
FOR (n:GraphCRMDemo) REQUIRE (n.scope, n.key) IS UNIQUE
