import {test,expect,Page} from '@playwright/test';

async function teacher(page:Page,automatic=false){
 const writes:any[]=[];
 const q={id:1,outcome_id:'binary',kind:'mcq',difficulty:'easy',prompt:'Convert decimal thirteen to binary.',status:'approved',options:[{id:'A',text:'1101'},{id:'B',text:'1110'},{id:'C',text:'1100'},{id:'D',text:'1011'}],key:{answer:'A'},explanation:'Thirteen is eight plus four plus one.',rubric:[],sources:[]};
 await page.route('**/api/**',async route=>{
  const path=new URL(route.request().url()).pathname;let data:any=[];
  if(path==='/api/me')data={id:2,name:'Teacher',email:'teacher@example.invalid',role:'teacher',grade:12,language:'en'};
  else if(path==='/api/classes')data=[{id:7,name:'ICT class',grade:12,members:0}];
  else if(path==='/api/curriculum')data={units:[{id:3,name:'Data representation',outcomes:[{id:'binary',level:'3.1',text:'Binary place values',verified:true},{id:'hex',level:'3.2',text:'Convert hexadecimal numbers',verified:true}]}]};
  else if(path==='/api/coverage')data={outcomes:[]};
  else if(path==='/api/questions'){const follow={...q,id:2,status:automatic?'draft':'approved',prompt:'Convert decimal five to binary.',is_follow_up:automatic};data=automatic?[{...q,status:'draft',follow_up:follow},follow]:[q,follow]}
  else if(path==='/api/questions/1/support')data=null;
  else if(path==='/api/questions/2/translation')data={original:{...q,id:2,prompt:'Convert decimal five to binary.'},content:null,reviewed:false};
  else if(path==='/api/classes/7/students')data={students:[]};
  else if(path==='/api/classes/7/teaching-plan')data={learners:0,outcomes:[],readiness:'No teacher-defined prerequisites available for this topic',method:'Teacher-defined prerequisites.'};
  if(['POST','PUT','DELETE'].includes(route.request().method())){writes.push({path,body:route.request().postDataJSON()});data={ok:true}}
  await route.fulfill({contentType:'application/json',body:JSON.stringify(data)});
 });await page.goto('/');return writes;
}

test('automatic follow-up replaces the separate setup and is reviewed with its main question',async({page})=>{
 const writes=await teacher(page,true);await page.getByRole('button',{name:'Question bank',exact:true}).click();
 await expect(page.getByText('Teach a mistake and prepare a recheck',{exact:true})).toHaveCount(0);
 await expect(page.locator('.question-detail')).toHaveCount(1);await page.locator('.question-detail summary').click();
 await expect(page.getByRole('region',{name:'Generated follow-up',exact:true})).toContainText('Convert decimal five');
 const approve=page.getByRole('button',{name:'Approve question and follow-up',exact:true});await expect(approve).toBeDisabled();
 await page.getByRole('textbox',{name:'Review reason',exact:true}).fill('Both examples, answers and source passages checked');
 await expect(approve).toBeDisabled();await page.getByRole('checkbox',{name:'I reviewed the main question and follow-up, their answers, explanations and sources',exact:true}).check();await approve.click();
 await expect.poll(()=>writes.filter(w=>w.path==='/api/questions/1/review-pair').length).toBe(1);
 expect(writes.find(w=>w.path==='/api/questions/1/review-pair').body.decision).toBe('approved');
 await page.getByRole('button',{name:'Sinhala follow-up translation / review',exact:true}).click();
 await expect(page.getByRole('dialog')).toContainText('Convert decimal five to binary.');
});

test('teacher records the prerequisite to check before the next concept',async({page})=>{
 const writes=await teacher(page);await page.getByRole('button',{name:'My classes',exact:true}).click();
 const plan=page.getByRole('region',{name:'Teaching priorities',exact:true});await plan.getByRole('combobox',{name:'Concept I want to teach next',exact:true}).selectOption('hex');
 await plan.locator('summary').filter({hasText:'Set prerequisite concepts'}).click();
 await plan.getByRole('combobox',{name:'Teach this first',exact:true}).selectOption('binary');
 await plan.getByRole('textbox',{name:'Why it is needed',exact:true}).fill('Understand positional values before changing the base.');
 await plan.getByRole('button',{name:'Save prerequisite',exact:true}).click();
 await expect.poll(()=>writes.filter(w=>w.path==='/api/teaching/prerequisites').length).toBe(1);
 expect(writes.find(w=>w.path==='/api/teaching/prerequisites').body).toMatchObject({outcome_id:'hex',prerequisite_id:'binary'});
});
