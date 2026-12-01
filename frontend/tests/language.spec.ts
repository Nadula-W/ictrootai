import {test,expect} from '@playwright/test';

test('Sinhala preference changes navigation and titles while source wording stays English',async({page})=>{
 let language='en';
 await page.route('**/api/**',async route=>{
  const path=new URL(route.request().url()).pathname;
  if(path==='/api/me'&&route.request().method()==='PATCH')language=route.request().postDataJSON().language;
  let data:unknown=[];
  if(path==='/api/me')data={id:2,name:'Fixture Teacher',email:'teacher@example.invalid',role:'teacher',grade:12,language};
  if(path==='/api/curriculum')data={units:[{id:3,name:'Data Representation',verified:true,grade:null,outcomes:[{id:'NIE2017-3.1-04',text:'Converts decimal integers into binary',level:'3.1',verified:true,source_page:21,catalogued:true}]}]};
  if(path==='/api/coverage')data={outcomes:[],covered_outcomes:0,imported_outcomes:1,warning:'Examination applicability requires confirmation.'};
  await route.fulfill({contentType:'application/json',body:JSON.stringify(data)});
 });
 await page.goto('/');
 await page.getByRole('button',{name:'English',exact:true}).click();
 await page.getByRole('button',{name:'පැතිකඩ',exact:true}).click();
 await expect(page.getByRole('heading',{name:'ඔබට ගැළපෙන ලෙස සකසන්න.'})).toBeVisible();
 await expect(page.locator('html')).toHaveAttribute('lang','si');
 await page.getByRole('button',{name:'විෂය නිර්දේශය',exact:true}).click();
 await page.getByText('Data Representation',{exact:true}).click();
  await page.locator('.syllabus-level > summary').first().click();
 await expect(page.getByText('Converts decimal integers into binary',{exact:true})).toBeVisible();
 await expect(page.getByText('NIE2017-3.1-04',{exact:true})).toBeVisible();
});

test('switching to Sinhala reloads practice content and preserves the selected answer',async({page})=>{
 let language='en';const submitted:any[]=[];
 const original={id:1,outcome_id:'binary',kind:'mcq',difficulty:'easy',prompt:'Which number is binary thirteen?',options:[{id:'A',text:'1110'},{id:'B',text:'1101'}]};
 const translated={...original,prompt:'දශම දහතුන නිරූපණය කරන ද්විමය සංඛ්‍යාව කුමක්ද?',language:'si'};
 await page.route('**/api/**',async route=>{
  const path=new URL(route.request().url()).pathname;let data:any=[];
  if(path==='/api/me'&&route.request().method()==='PATCH')language=route.request().postDataJSON().language;
  if(path==='/api/me')data={id:1,name:'Student',email:'student@example.invalid',role:'student',grade:12,language};
  else if(path==='/api/curriculum')data={units:[]};else if(path==='/api/coverage')data={outcomes:[]};
  else if(path==='/api/revision')data={outcomes:[]};
  else if(path==='/api/practice')data={questions:[language==='si'?translated:original],message:''};
  else if(path==='/api/practice/1')data=language==='si'?translated:original;
  else if(path==='/api/practice/1/submit'){submitted.push(route.request().postDataJSON());data={id:77,score:0,pending:false,reason:'Marked',correct_answer:{answer:'B'},correct_answer_text:'1101',explanation:'දහතුන යනු අට, හතර සහ එක යන අගයන්ගේ එකතුවයි.',rubric:[]}}
  await route.fulfill({contentType:'application/json',body:JSON.stringify(data)});
 });
 await page.goto('/');await page.getByRole('button',{name:'Recommended practice',exact:true}).click();
 await page.locator('.practice-options button').filter({hasText:'1110'}).click();
 await page.getByRole('button',{name:'English',exact:true}).click();
 await expect(page.getByRole('heading',{name:translated.prompt,exact:true})).toBeVisible();
 await expect(page.locator('.practice-options button').filter({hasText:'1110'})).toHaveAttribute('aria-pressed','true');
 await page.getByRole('button',{name:'පිළිතුර යොමු කරන්න',exact:true}).click();
 await expect(page.getByText('දහතුන යනු අට, හතර සහ එක යන අගයන්ගේ එකතුවයි.',{exact:true})).toBeVisible();
 expect(submitted[0].value).toBe('A');
});

test('Sinhala review loads saved text and requires saving edits before approval',async({page})=>{
 const writes:any[]=[];const q={id:1,outcome_id:'binary',kind:'mcq',difficulty:'easy',prompt:'Which binary number is thirteen?',status:'approved',options:[{id:'A',text:'1110'},{id:'B',text:'1101'},{id:'C',text:'1100'},{id:'D',text:'1111'}],key:{answer:'B'},explanation:'Thirteen is eight plus four plus one.',sources:[],rubric:[]};
 await page.route('**/api/**',async route=>{
  const path=new URL(route.request().url()).pathname;let data:any=[];
  if(path==='/api/me')data={id:2,name:'Teacher',email:'teacher@example.invalid',role:'teacher',grade:12,language:'en'};
  else if(path==='/api/questions')data=[q];else if(path==='/api/curriculum')data={units:[]};else if(path==='/api/coverage')data={outcomes:[]};
  else if(path==='/api/questions/1/translation')data={original:q,reviewed:false,content:{prompt:'දහතුන නිරූපණය කරන ද්විමය සංඛ්‍යාව කුමක්ද?',options:q.options,feedback_explanation:'දහතුන යනු අට, හතර සහ එක යන අගයන්ගේ එකතුවයි.'}};
  if(['PUT','POST'].includes(route.request().method())){writes.push({path,body:route.request().postDataJSON()});data={ok:true}}
  await route.fulfill({contentType:'application/json',body:JSON.stringify(data)});
 });await page.goto('/');await page.getByRole('button',{name:'Question bank',exact:true}).click();await page.locator('.question-detail summary').click();
 await page.getByRole('button',{name:/Sinhala translation draft/}).click();const dialog=page.getByRole('dialog');
 const approve=dialog.getByRole('button',{name:'සිංහල පරිවර්තනය අනුමත කරන්න',exact:true});await expect(approve).toBeDisabled();
 await dialog.getByRole('textbox',{name:'සිංහල ප්‍රශ්නය',exact:true}).fill('දශම දහතුන නිරූපණය කරන ද්විමය සංඛ්‍යාව කුමක්ද?');
 await dialog.getByRole('textbox',{name:'Translation review reason',exact:true}).fill('Sinhala wording and numeric options checked');
 await expect(dialog.getByRole('checkbox')).toBeDisabled();
 await dialog.getByRole('button',{name:'සිංහල කෙටුම්පත සුරකින්න',exact:true}).click();await dialog.getByRole('checkbox').check();await approve.click();
 await expect.poll(()=>writes.some(w=>w.path.endsWith('/translation/review'))).toBe(true);
 expect(writes.find(w=>w.path.endsWith('/translation')).body.options.map((o:any)=>o.id)).toEqual(['A','B','C','D']);
});
