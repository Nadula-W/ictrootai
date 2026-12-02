import {test,expect} from '@playwright/test';

test('teacher question language can be Sinhala while navigation, titles and source wording stay English',async({page})=>{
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
 await page.getByRole('combobox',{name:'Question language',exact:true}).selectOption('si');
 await expect.poll(()=>language).toBe('si');
 await expect(page.getByRole('combobox',{name:'Question language',exact:true})).toHaveValue('si');
 await page.getByRole('button',{name:'Profile',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Make this space yours.'})).toBeVisible();
 await expect(page.locator('html')).toHaveAttribute('lang','en');
 await page.getByRole('button',{name:'Curriculum',exact:true}).click();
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
 await page.getByRole('combobox',{name:'Question language',exact:true}).selectOption('si');
 await expect(page.getByRole('heading',{name:translated.prompt,exact:true})).toBeVisible();
 await expect(page.locator('.practice-options button').filter({hasText:'1110'})).toHaveAttribute('aria-pressed','true');
 await page.getByRole('button',{name:'Submit answer',exact:true}).click();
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
 const approve=dialog.getByRole('button',{name:'Approve Sinhala translation',exact:true});await expect(approve).toBeDisabled();
 await dialog.getByRole('textbox',{name:'Sinhala question',exact:true}).fill('දශම දහතුන නිරූපණය කරන ද්විමය සංඛ්‍යාව කුමක්ද?');
 await dialog.getByRole('textbox',{name:'Translation review reason',exact:true}).fill('Sinhala wording and numeric options checked');
 await expect(dialog.getByRole('checkbox')).toBeDisabled();
 await dialog.getByRole('button',{name:'Save Sinhala draft',exact:true}).click();await dialog.getByRole('checkbox').check();await approve.click();
 await expect.poll(()=>writes.some(w=>w.path.endsWith('/translation/review'))).toBe(true);
 expect(writes.find(w=>w.path.endsWith('/translation')).body.options.map((o:any)=>o.id)).toEqual(['A','B','C','D']);
});

test('teacher language selector changes question, options and answer while dashboard controls stay English',async({page})=>{
 let language='en';
 const question={id:1,outcome_id:'os',kind:'mcq',difficulty:'easy',prompt:'Which item is system software?',status:'approved',options:[{id:'A',text:'Operating system'},{id:'B',text:'Web browser'}],key:{answer:'A'},explanation:'An operating system manages hardware.',sources:[],rubric:[]};
 const display={prompt:'පද්ධති මෘදුකාංගයක් වන්නේ කුමක්ද?',options:[{id:'A',text:'මෙහෙයුම් පද්ධතිය'},{id:'B',text:'වෙබ් බ්‍රවුසරය'}],answer_text:'මෙහෙයුම් පද්ධතිය',explanation:'මෙහෙයුම් පද්ධතිය දෘඩාංග සම්පත් කළමනාකරණය කරයි.',language:'si',language_notice:null};
 await page.route('**/api/**',async route=>{
  const path=new URL(route.request().url()).pathname;let data:any=[];
  if(path==='/api/me'&&route.request().method()==='PATCH')language=route.request().postDataJSON().language;
  if(path==='/api/me')data={id:2,name:'Teacher',email:'teacher@example.invalid',role:'teacher',grade:12,language};
  else if(path==='/api/questions')data=[{...question,...(language==='si'?{display}:{})}];
  else if(path==='/api/curriculum')data={units:[]};else if(path==='/api/coverage')data={outcomes:[]};
  await route.fulfill({contentType:'application/json',body:JSON.stringify(data)});
 });
 await page.goto('/');await page.getByRole('combobox',{name:'Question language',exact:true}).selectOption('si');
 await expect(page.getByRole('combobox',{name:'Question language',exact:true})).toHaveValue('si');
 await page.getByRole('button',{name:'Question bank',exact:true}).click();
 await page.getByRole('heading',{name:display.prompt,exact:true}).click();
 await expect(page.getByText(display.explanation,{exact:true})).toBeVisible();
 await expect(page.getByText(display.answer_text,{exact:true})).toBeVisible();
 await expect(page.locator('.question-detail pre')).toContainText(display.options[1].text);
 await expect(page.getByRole('button',{name:'Overview',exact:true})).toBeVisible();
 await expect(page.getByRole('heading',{name:'Good learning starts with good questions.',exact:true})).toBeVisible();
 await page.getByRole('combobox',{name:'Question language',exact:true}).selectOption('en');
 await expect(page.getByRole('heading',{name:question.prompt,exact:true})).toBeVisible();
 await expect(page.locator('html')).toHaveAttribute('lang','en');
});

test('question bank Sinhala generation sends the language and displays native Sinhala drafts',async({page})=>{
 let language='en',generated=false;const requests:any[]=[];
 const question={id:8,outcome_id:'verified',original_language:'si',kind:'mcq',difficulty:'medium',prompt:'පද්ධති මෘදුකාංගයක් වන්නේ කුමක්ද?',status:'draft',options:[{id:'A',text:'මෙහෙයුම් පද්ධතිය'},{id:'B',text:'වෙබ් බ්‍රවුසරය'},{id:'C',text:'වචන සකසනය'},{id:'D',text:'පැතුරුම්පත'}],key:{answer:'A'},explanation:'මෙහෙයුම් පද්ධතිය දෘඩාංග සම්පත් කළමනාකරණය කරයි.',sources:[1],rubric:[]};
 await page.route('**/api/**',async route=>{
  const path=new URL(route.request().url()).pathname;let data:any=[];
  if(path==='/api/me'&&route.request().method()==='PATCH')language=route.request().postDataJSON().language;
  if(path==='/api/me')data={id:2,name:'Teacher',email:'teacher@example.invalid',role:'teacher',grade:12,language};
  else if(path==='/api/curriculum')data={units:[{id:5,name:'Operating systems',outcomes:[{id:'verified',level:'5.1',text:'Defines operating systems',verified:true}]}]};
  else if(path==='/api/coverage')data={outcomes:[]};
  else if(path==='/api/ai/readiness')data={ready:true,message:'Reviewed local resources available.'};
  else if(path==='/api/questions')data=generated?[{...question,follow_up:{...question,id:9,prompt:'මෙහෙයුම් පද්ධතියක කාර්යයක් වන්නේ කුමක්ද?'}}]:[];
  else if(path==='/api/ai/generate'){requests.push(route.request().postDataJSON());generated=true;data={id:8,follow_up_id:9,status:'draft'}}
  await route.fulfill({contentType:'application/json',body:JSON.stringify(data)});
 });
 await page.goto('/');await page.getByRole('button',{name:'Question bank',exact:true}).click();
 await page.getByRole('combobox',{name:'Generation language',exact:true}).selectOption('si');
 await expect(page.getByRole('combobox',{name:'Generation language',exact:true})).toHaveValue('si');
 await page.getByLabel('Learning outcome').selectOption('verified');
 await page.getByRole('button',{name:'Generate AI drafts',exact:true}).click();
 await page.getByRole('heading',{name:question.prompt,exact:true}).click();
 await expect(page.getByText(question.explanation,{exact:true}).first()).toBeVisible();
 await expect(page.getByRole('region',{name:'Generated follow-up',exact:true})).toContainText('මෙහෙයුම් පද්ධතියක කාර්යයක්');
 await expect(page.getByRole('button',{name:/Sinhala translation draft/})).toHaveCount(0);
 await expect(page.getByRole('heading',{name:'Good learning starts with good questions.',exact:true})).toBeVisible();
 expect(requests).toHaveLength(1);expect(requests[0].language).toBe('si');
});
