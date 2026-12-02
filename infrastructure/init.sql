CREATE TABLE asset (id text PRIMARY KEY, kind text NOT NULL, status text NOT NULL);
CREATE TABLE maintenance (id integer PRIMARY KEY, asset_id text REFERENCES asset(id), note text NOT NULL);
INSERT INTO asset VALUES ('SIM-101','compute','healthy'),('SIM-102','storage','warning'),('SIM-103','network','healthy');
INSERT INTO maintenance VALUES (1,'SIM-102','Synthetic inspection');
