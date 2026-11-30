import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {PGlite} from '@electric-sql/pglite';

test('PostgreSQL schema enforces relations, deduplication, aggregates and immutable audit',async()=>{
 const db=new PGlite();
 try {
  await db.exec(await readFile(new URL('../database/001_schema.sql',import.meta.url),'utf8'));
  const one=async(sql,params=[])=>(await db.query(sql,params)).rows[0];
  const d=await one("INSERT INTO departments(name) VALUES('Finance') RETURNING id");
  const e=await one("INSERT INTO employees(display_name,email,department_id) VALUES('Test Employee','test@example.com',$1) RETURNING id",[d.id]);
  await assert.rejects(()=>db.query("INSERT INTO employees(display_name,email,department_id) VALUES('Duplicate','test@example.com',$1)",[d.id]));
  await assert.rejects(()=>db.query("INSERT INTO employees(display_name,email,department_id) VALUES('Orphan','orphan@example.com',gen_random_uuid())"));
  const u=await one("INSERT INTO app_users(subject) VALUES('test-subject') RETURNING id");
  const t=await one("INSERT INTO simulation_templates(code,category) VALUES('test','email') RETURNING id");
  const v=await one("INSERT INTO template_versions(template_id,version,locale,subject,body_text) VALUES($1,1,'en','Test','Test') RETURNING id",[t.id]);
  const c=await one("INSERT INTO campaigns(name,template_version_id,created_by) VALUES('Test campaign',$1,$2) RETURNING id",[v.id,u.id]);
  const r=await one("INSERT INTO campaign_recipients(campaign_id,employee_id,department_at_enrollment_id,delivery_state) VALUES($1,$2,$3,'delivered') RETURNING id",[c.id,e.id,d.id]);
  await assert.rejects(()=>db.query("INSERT INTO campaign_recipients(campaign_id,employee_id,department_at_enrollment_id) VALUES($1,$2,$3)",[c.id,e.id,d.id]));
  for(const id of ['click1','click2'])await db.query("INSERT INTO interaction_events(recipient_id,kind,source,source_event_id) VALUES($1,'clicked','demo',$2)",[r.id,id]);
  await assert.rejects(()=>db.query("INSERT INTO interaction_events(recipient_id,kind,source,source_event_id) VALUES($1,'clicked','demo','click1')",[r.id]));
  const metrics=await one('SELECT * FROM campaign_metrics WHERE id=$1',[c.id]);
  assert.equal(Number(metrics.recipients),1);assert.equal(Number(metrics.clicked),1);assert.equal(Number(metrics.delivered),1);
  const m=await one("INSERT INTO training_modules(code,category,duration_minutes) VALUES('test','email',8) RETURNING id");
  const tv=await one("INSERT INTO training_versions(module_id,version,locale,title,content) VALUES($1,1,'en','Test','Lesson') RETURNING id",[m.id]);
  await db.query("INSERT INTO training_assignments(employee_id,training_version_id,assigned_by,due_at) VALUES($1,$2,$3,now()+interval '7 days')",[e.id,tv.id,u.id]);
  await assert.rejects(()=>db.query("INSERT INTO training_assignments(employee_id,training_version_id,assigned_by,due_at) VALUES($1,$2,$3,now()+interval '7 days')",[e.id,tv.id,u.id]));
  await db.query("INSERT INTO audit_logs(actor_id,action,entity_type) VALUES($1,'test','test')",[u.id]);
  await assert.rejects(()=>db.query("DELETE FROM audit_logs"));
  await assert.rejects(()=>db.query("UPDATE audit_logs SET action='tampered'"));
  const tables=await db.query("SELECT tablename FROM pg_tables WHERE schemaname='public'");
  assert.equal(tables.rows.length,28);
  await db.exec(await readFile(new URL('../database/002_user_management.sql',import.meta.url),'utf8'));
  await db.exec(await readFile(new URL('../database/002_user_management.sql',import.meta.url),'utf8'));
  const adminPerms=(await db.query("SELECT p.code FROM roles r JOIN role_permissions rp ON rp.role_id=r.id JOIN permissions p ON p.id=rp.permission_id WHERE r.code='administrator'")).rows.map(r=>r.code);
  assert.ok(adminPerms.includes('users:manage'));
  const employeePerms=(await db.query("SELECT p.code FROM roles r JOIN role_permissions rp ON rp.role_id=r.id JOIN permissions p ON p.id=rp.permission_id WHERE r.code='employee'")).rows.map(r=>r.code);
  assert.deepEqual(employeePerms,['training:self']);
  await db.query("UPDATE app_users SET email='admin@example.com' WHERE id=$1",[u.id]);
  await assert.rejects(()=>db.query("INSERT INTO app_users(subject,email) VALUES('other','ADMIN@example.com')"));
  await db.query("INSERT INTO auth_sessions(token_hash,user_id,expires_at) VALUES('hashed-test-token',$1,now()+interval '1 hour')",[u.id]);
  assert.equal((await db.query("SELECT user_id FROM auth_sessions WHERE token_hash='hashed-test-token' AND expires_at>now()")).rows.length,1);
  await db.query("UPDATE auth_sessions SET expires_at=now()-interval '1 second'");
  assert.equal((await db.query("SELECT user_id FROM auth_sessions WHERE expires_at>now()")).rows.length,0);
 } finally {await db.close()}
});
