CREATE TABLE users(id TEXT PRIMARY KEY, paused INTEGER DEFAULT 0, heartbeat INTEGER DEFAULT 0);
INSERT INTO users(id) VALUES('owner');
CREATE TABLE series(id TEXT PRIMARY KEY, owner TEXT REFERENCES users(id) DEFAULT 'owner', config TEXT NOT NULL, updated INTEGER);
CREATE TABLE jobs(id TEXT PRIMARY KEY,owner TEXT DEFAULT 'owner' REFERENCES users(id),project TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'Draft',created INTEGER NOT NULL,updated INTEGER NOT NULL,attempts INTEGER DEFAULT 0,lease TEXT,report TEXT,error TEXT,due INTEGER,video TEXT,session TEXT,channel TEXT,policy TEXT,hash TEXT UNIQUE);
CREATE INDEX pending ON jobs(state,due,created);
CREATE TABLE assets(id TEXT PRIMARY KEY,name TEXT,license TEXT,origin TEXT,created INTEGER,owner TEXT DEFAULT 'owner' REFERENCES users(id));
CREATE TABLE channels(id TEXT PRIMARY KEY,name TEXT,credential TEXT,owner TEXT DEFAULT 'owner' REFERENCES users(id));
CREATE TABLE usage(day TEXT,provider TEXT,n INTEGER DEFAULT 0,PRIMARY KEY(day,provider));
CREATE TABLE audit(id INTEGER PRIMARY KEY,ts INTEGER,action TEXT,job TEXT);
CREATE TABLE auth(id TEXT PRIMARY KEY,value TEXT,expires INTEGER);
CREATE TABLE snapshots(id INTEGER PRIMARY KEY,channel TEXT,ts INTEGER,metrics TEXT);
CREATE TABLE schedules(series TEXT PRIMARY KEY REFERENCES series(id),slot TEXT,enabled INTEGER DEFAULT 0);
CREATE TRIGGER history AFTER UPDATE OF state ON jobs WHEN NEW.state != OLD.state BEGIN
 INSERT INTO audit(ts,action,job) VALUES(NEW.updated,NEW.state,NEW.id);
END;
