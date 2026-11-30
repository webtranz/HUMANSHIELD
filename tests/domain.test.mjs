import test from 'node:test';
import assert from 'node:assert/strict';
import {calculateRisk,campaignInput,csvCell,riskBand} from '../src/domain.mjs';
test('opening and repeated events do not inflate risk',()=>{assert.equal(calculateRisk(['opened']),20);assert.equal(calculateRisk(['clicked','clicked']),55)});
test('reporting offsets risk and score remains bounded',()=>{assert.equal(calculateRisk(['reported']),0);assert.equal(calculateRisk(['clicked','replied','reported']),60)});
test('risk bands have explicit inclusive boundaries',()=>{assert.equal(riskBand(34),'Low');assert.equal(riskBand(35),'Moderate');assert.equal(riskBand(60),'High')});
test('campaign audience is derived from employees',()=>{const c=campaignInput({name:' Finance check ',department:'Finance',date:'2026-12-03'});assert.equal(c.recipients,2);assert.equal(c.name,'Finance check')});
test('invalid names and departments rejected',()=>{assert.throws(()=>campaignInput({name:' ',department:'Finance',date:'2026-12-03'}));assert.throws(()=>campaignInput({name:'Example',department:'Unknown',date:'2026-12-03'}))});
test('CSV neutralizes formulas and escapes quotes',()=>{assert.equal(csvCell('=1+1'),'"\'=1+1"');assert.equal(csvCell('a"b'),'"a""b"')});
