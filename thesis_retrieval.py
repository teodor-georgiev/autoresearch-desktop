"""Persistent lexical index for thesis evidence; original pages remain authoritative."""
import sqlite3
def indexed_search(c,project,tokens,limit):
 # External-content FTS preserves canonical page text, avoids a second text store.
 # Build once, then keep the index synchronized transactionally.
 if not c.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='thesis_fts_insert'").fetchone():
  # Serialize first-use migration against other writers and recheck after lock.
  c.execute("BEGIN IMMEDIATE")
  try:
   c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS thesis_fts USING fts5(body, project, content='thesis_pages', content_rowid='rowid', tokenize='unicode61 remove_diacritics 2')")
  except sqlite3.OperationalError as e:
   if "no such module: fts5" in str(e).lower():return None
   raise
  if not c.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='thesis_fts_insert'").fetchone():
   c.execute("INSERT INTO thesis_fts(thesis_fts) VALUES('rebuild')")
   c.execute("CREATE TRIGGER thesis_fts_insert AFTER INSERT ON thesis_pages BEGIN INSERT INTO thesis_fts(rowid,body,project) VALUES(new.rowid,new.body,new.project); END")
   c.execute("CREATE TRIGGER thesis_fts_delete AFTER DELETE ON thesis_pages BEGIN INSERT INTO thesis_fts(thesis_fts,rowid,body,project) VALUES('delete',old.rowid,old.body,old.project); END")
   c.execute("CREATE TRIGGER thesis_fts_update AFTER UPDATE ON thesis_pages BEGIN INSERT INTO thesis_fts(thesis_fts,rowid,body,project) VALUES('delete',old.rowid,old.body,old.project); INSERT INTO thesis_fts(rowid,body,project) VALUES(new.rowid,new.body,new.project); END")
 # Tokens are normalized by the caller; quote each token and use bound parameters.
 def quoted(s):return '"'+s.replace('"','""')+'"'
 expression="project:"+quoted(project)+" AND body:("+ " OR ".join(quoted(t) for t in sorted(tokens)[:64])+")"
 rows=c.execute("""SELECT t.attachment,t.page,t.body,a.name,d.sha256,-bm25(thesis_fts,1.0,0.0) AS relevance FROM thesis_fts JOIN thesis_pages t ON t.rowid=thesis_fts.rowid JOIN attachments a ON a.id=t.attachment AND a.project=t.project JOIN thesis_documents d ON d.project=t.project AND d.attachment=t.attachment WHERE thesis_fts MATCH ? AND t.project=? AND t.scanned=0 ORDER BY relevance DESC,t.attachment,t.page LIMIT ?""",(expression,project,limit)).fetchall()
 return rows
