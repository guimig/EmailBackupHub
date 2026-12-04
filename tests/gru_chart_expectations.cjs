'use strict';

// Test oracle: group the raw rows independently of ChartExplorer. Reuse only
// the separately tested number parser, not the chart builder or rendered DOM.
const Filters=require('../assets/js/report-viewer-filters.js');
const MONTHS=['JAN','FEV','MAR','ABR','MAI','JUN','JUL','AGO','SET','OUT','NOV','DEZ'];
const DIMENSION='Emissão - Mês';

function monthOrder(key){
  const match=/^(JAN|FEV|MAR|ABR|MAI|JUN|JUL|AGO|SET|OUT|NOV|DEZ|0[1-9]|1[0-2])\/(20\d{2})$/i.exec(key);
  if(!match)throw new Error('GRU fixture has a non-civil or invalid emission month');
  const label=match[1].toUpperCase();
  const month=MONTHS.includes(label)?MONTHS.indexOf(label)+1:Number(label);
  return Number(match[2])*100+month;
}

function gruExpectations(report){
  const measures=report.columns.filter(name=>/Movim\. Líquido/.test(name));
  if(measures.length!==1)throw new Error('GRU fixture must identify exactly one net movement measure');
  const measure=measures[0], groups=new Map(), countsByMonth=new Map();
  for(const row of report.rows){
    const key=String(row[DIMENSION]??'').trim();
    const order=monthOrder(key);
    countsByMonth.set(order,(countsByMonth.get(order)||0)+1);
    const value=Filters.parseNumber(row[measure]);
    if(value===null)continue;
    const group=groups.get(key)||{key,order,cents:0,count:0};
    const cents=Math.round(value*100);
    if(!Number.isSafeInteger(cents)||!Number.isSafeInteger(group.cents+cents))
      throw new Error('GRU fixture exceeds safe cent arithmetic');
    group.cents+=cents;
    group.count++;
    groups.set(key,group);
  }
  const points=[...groups.values()].sort((a,b)=>a.order-b.order);
  if(!points.length)throw new Error('GRU fixture lacks valid net movements');
  if(points.length>30)throw new Error('GRU monthly coverage exceeds the chart test limit');
  if(points.some((p,i)=>i&&p.order===points[i-1].order))
    throw new Error('GRU fixture uses ambiguous labels for the same civil month');
  return {
    measure,points,totalRows:report.rows.length,sourceMonthCount:countsByMonth.size,
    firstCount:countsByMonth.get(points[0].order),
    pieRefusal:points.length>10?'categories':
      (points.some(p=>p.cents<0)||points.reduce((sum,p)=>sum+p.cents,0)<=0?'signed':'none')
  };
}

module.exports={gruExpectations};
