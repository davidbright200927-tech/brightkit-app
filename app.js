const $=(s,c=document)=>c.querySelector(s), $$=(s,c=document)=>[...c.querySelectorAll(s)];
const container=$('#viewContainer'), title=$('#viewTitle'), dateLabel=$('#dateLabel');
const viewTitles={today:'Good morning, Alex.',life:'Build the life you want.',money:'Know where your money goes.',content:'Create with intention.'};
const saved=JSON.parse(localStorage.getItem('brightkit')||'{}');

function formatDate(){return new Intl.DateTimeFormat('en',{weekday:'long',month:'long',day:'numeric'}).format(new Date()).toUpperCase()}
dateLabel.textContent=formatDate();

const earningTasks=saved.earningTasks||[
  {name:'Complete a 10-minute survey',reward:4,category:'Quick task',status:'available',done:false},
  {name:'Take 5 photos of a local product',reward:12,category:'Photo task',status:'available',done:false},
  {name:'Write a short product review',reward:8,category:'Writing',status:'available',done:false},
  {name:'Help test a new website',reward:20,category:'Testing',status:'available',done:false}
];
earningTasks.forEach(task=>{if(!task.status)task.status=task.done?'approved':'available'});

function taskActionLabel(task){
  return task.status==='working'?'Continue':task.status==='submitted'?'Pending':task.status==='approved'?'Completed':'Start task';
}

function earnedTotal(){
  const taskEarnings=10+earningTasks.reduce((sum,t)=>sum+(t.status==='approved'||t.done?t.reward:0),0);
  const withdrawn=(saved.cashouts||[]).reduce((sum,cashout)=>sum+cashout.amount,0);
  return Math.max(0,taskEarnings-withdrawn);
}

function todayView(){
  const profileName=saved.profile?.name||'Alex Morgan';
  const initials=profileName.split(' ').map(part=>part[0]).join('').slice(0,2).toUpperCase();
  const tasks=saved.tasks||[
    {name:'Plan the week',time:'8:30 AM',done:true},{name:'Deep work session',time:'10:00 AM',done:false},{name:'Review monthly budget',time:'3:00 PM',done:false},{name:'30-minute walk',time:'6:30 PM',done:false}
  ];
  container.innerHTML=`<div class="dashboard-grid"><div><article class="card focus-card"><span class="tag">Today's focus</span><h2>Finish the first draft.</h2><button class="text-button" style="color:#d9ff62;text-align:left" data-action="focus">Mark complete →</button></article><article class="card" style="margin-top:18px"><div class="card-head"><h2>Today's plan</h2><div class="progress-ring"><strong>${tasks.filter(t=>t.done).length}/${tasks.length}</strong></div></div><div>${tasks.map((t,i)=>`<div class="task-row ${t.done?'done':''}"><button class="check" data-task="${i}" aria-label="Toggle ${t.name}"></button><span class="task-name">${t.name}</span><span class="task-time">${t.time}</span></div>`).join('')}</div></article></div><div><article class="card profile-card"><div class="person-visual"><div class="person-head"></div><div class="person-body"></div><span class="person-status">● Active</span></div><div class="profile-details"><p class="eyebrow">MY PROFILE</p><h2>${profileName}</h2><span>${initials}</span><small>${saved.profile?.country||'BrightHope member'}</small></div></article><article class="card earn-card"><div class="card-head"><div><p class="eyebrow">Earn today · $10 welcome bonus</p><h2>$${earnedTotal()} earned</h2></div><button class="text-button" data-open-earn>See tasks</button></div><div class="earn-preview">${earningTasks.slice(0,3).map((t,i)=>`<div class="earn-preview-row ${t.done?'done':''}"><button class="check" data-earn="${i}" aria-label="Complete ${t.name}"></button><span>${t.name}</span><strong>+$${t.reward}</strong></div>`).join('')}</div></article><article class="card" style="margin-top:18px"><div class="card-head"><h2>This week</h2><button class="text-button">View all</button></div><div class="stat-grid"><div class="stat"><span>Habits</span><strong>86%</strong></div><div class="stat"><span>Focus</span><strong>12h</strong></div><div class="stat"><span>Saved</span><strong>$420</strong></div><div class="stat"><span>Posts</span><strong>3</strong></div></div></article></div></div>`;
  bindTasks(tasks);
  $$('[data-earn]').forEach(btn=>btn.onclick=()=>toggleEarningTask(+btn.dataset.earn));
  $('[data-open-earn]').onclick=()=>setView('money');
};

function toggleEarningTask(index){
  openTask(index);
}

async function openTask(index){
  const task=earningTasks[index];
  if(task.status==='approved')return toast('This task is already completed');
  if(task.status==='submitted')return toast('Your work is waiting for approval');
  if(task.status==='available'){
    try{
      const response=await fetch('/api/tasks/'+(index+1)+'/start',{method:'POST',credentials:'include'});
      const result=await response.json();
      if(!response.ok)throw new Error(result.error||'Could not start task');
    }catch(error){return toast(error.message)}
    task.status='working';
  }
  saved.earningTasks=earningTasks;
  localStorage.setItem('brightkit',JSON.stringify(saved));

  const overlay=document.createElement('div');
  overlay.className='onboarding payout-modal';
  overlay.innerHTML=`<section class="onboarding-card task-modal" role="dialog" aria-modal="true" aria-labelledby="taskTitle">
    <div class="card-head"><div><p class="eyebrow">${task.category.toUpperCase()} · $${task.reward}</p><h2 id="taskTitle">${task.name}</h2></div><button class="icon-button payout-close" aria-label="Close">×</button></div>
    <div class="task-instructions"><strong>How to complete</strong><p>${taskInstructions(task)}</p></div>
    <form id="taskProofForm">
      <label>Work summary<textarea name="proof" rows="4" placeholder="Describe what you completed" required></textarea></label>
      <label>Proof link or reference<input name="link" type="text" placeholder="Optional link, file name, or reference" /></label>
      <p class="demo-note">Your submission will be reviewed by an administrator before earnings are added.</p>
      <button class="primary-button" type="submit">Submit completed work</button>
    </form>
  </section>`;
  document.body.appendChild(overlay);
  $('.payout-close').onclick=()=>overlay.remove();
  overlay.onclick=(event)=>{if(event.target===overlay)overlay.remove()};
  $('#taskProofForm').onsubmit=async(event)=>{
    event.preventDefault();
    const data=new FormData(event.currentTarget);
    if(!data.get('proof').trim())return;
    try{
      const response=await fetch('/api/tasks/'+(index+1)+'/submit',{method:'POST',headers:{'Content-Type':'application/json'},credentials:'include',body:JSON.stringify({proof:data.get('proof').trim(),link:String(data.get('link')||'').trim()})});
      const result=await response.json();
      if(!response.ok)throw new Error(result.error||'Submission failed');
      task.status='submitted';task.proof=data.get('proof').trim();task.link=String(data.get('link')||'').trim();task.submittedAt=new Date().toISOString();
      saved.earningTasks=earningTasks;localStorage.setItem('brightkit',JSON.stringify(saved));overlay.remove();
      if(document.querySelector('[data-view="money"].active'))moneyView();else todayView();toast('Work submitted for admin approval');
    }catch(error){toast(error.message)}
  };
}

function taskInstructions(task){
  const instructions={
    'Complete a 10-minute survey':'Answer the survey questions honestly and complete every required section.',
    'Take 5 photos of a local product':'Choose a local product and upload five clear photos showing different angles.',
    'Write a short product review':'Write an honest 150–250 word review covering quality, value, and use.',
    'Help test a new website':'Test the website on mobile, report usability issues, and describe one improvement.'
  };
  return instructions[task.name]||'Complete the task requirements and provide a clear summary of your work.';
}

function lifeView(){container.innerHTML=`<div class="section-grid"><article class="card wide-card"><div class="card-head"><h2>Daily habits</h2><button class="text-button">Edit</button></div>${[['Morning sunlight',4],['Read 20 pages',6],['Move for 30 min',5],['No-phone evening',3]].map(([n,d])=>`<div class="habit-row"><strong>${n}</strong><div class="habit-days">${[0,1,2,3,4,5,6].map	i=>`<i class="${i<d?'done':''}"></i>`).join('')}</div></div>`).join('')}</article><article class="card"><h2>December</h2><div class="calendar-grid" style="margin-top:18px">${Array.from({length:31},(_,i)=>`<span class="${i+1===11?'active-day':''}">${i+1}</span>`).join('')}</div></article><article class="card"><h2>Life balance</h2><div style="display:grid;gap:14px;margin-top:18px">${[['Health','78%','78'],['Relationships','64%','64'],['Growth','82%','82'],['Leisure','58%','58']].map(r=>`<div><div style="display:flex;justify-content:space-between;font-size:13px"><span>${r[0]}</span><span>${r[1]}</span></div><div class="bar-track" style="margin-top:7px"><div class="bar-fill" style="width:${r[2]}%"></div></div></div>`).join('')}</div></article></div>`}

function moneyView(){
  const payout=saved.payout||null;
  container.innerHTML=`<div class="section-grid">
    <article class="card money-hero"><span>Available balance</span><strong>$${earnedTotal()}</strong><small>${payout?'PayPal: '+payout.paypalEmail:'Add a PayPal account to cash out'}</small></article>
    <article class="card payout-card"><div class="card-head"><div><p class="eyebrow">WITHDRAW</p><h2>Cash out</h2></div><button class="primary-button compact-button" id="cashoutButton">Cash out</button></div><div class="payout-status"><span>Minimum payout</span><strong>$10</strong></div><div class="payout-status"><span>Processing time</span><strong>Instant</strong></div><div class="payout-status"><span>Fee</span><strong>$0</strong></div></article>
    <article class="card"><h2>Upcoming</h2><div style="margin-top:16px"><div class="task-row"><span class="task-name">Rent</span><strong>$1,240</strong></div><div class="task-row"><span class="task-name">Internet</span><strong>$65</strong></div><div class="task-row"><span class="task-name">Gym</span><strong>$45</strong></div></div></article>
    <article class="card wide-card"><div class="card-head"><div><p class="eyebrow">MONEY TASKS</p><h2>Earn more</h2></div><span class="earn-total">Available $54</span></div><div class="earning-list">${earningTasks.map((t,i)=>`<div class="earning-row ${t.status==='approved'||t.done?'done':''}"><button class="task-state-dot" data-earn-money="${i}" aria-label="${taskActionLabel(t)} ${t.name}">${t.status==='approved'||t.done?'✓':'›'}</button><div class="earning-info"><strong>${t.name}</strong><span>${t.category} · ${taskActionLabel(t)}</span></div><b>+$${t.reward}</b></div>`).join('')}</div></article>
  </div>`;
  $$('[data-earn-money]').forEach(btn=>btn.onclick=()=>{toggleEarningTask(+btn.dataset.earnMoney);moneyView()});
  $('#cashoutButton').onclick=openCashout;
}

function openCashout(){
  const payout=saved.payout||null;
  const overlay=document.createElement('div');
  overlay.className='onboarding payout-modal';
  overlay.innerHTML=`<section class="onboarding-card" role="dialog" aria-modal="true" aria-labelledby="payoutTitle">
    <div class="card-head"><div><p class="eyebrow">SECURE WITHDRAWAL</p><h2 id="payoutTitle">Cash out earnings</h2></div><button class="icon-button payout-close" aria-label="Close">×</button></div>
    <p class="onboarding-copy">Available balance: <strong>$${earnedTotal()}</strong></p>
    <form id="payoutForm">
      <label>Account holder name<input name="holder" type="text" autocomplete="off" value="${payout?.holder||saved.profile?.name||''}" placeholder="Name on PayPal account" required /></label>
      <label>PayPal email<input name="paypalEmail" type="email" value="${payout?.paypalEmail||''}" placeholder="Your PayPal email" required /></label>
      <label>Cashout amount<input name="amount" type="number" min="10" max="${earnedTotal()}" step="0.01" value="${Math.min(10,earnedTotal())}" required /></label>
      <p class="demo-note">Demo mode is active until PayPal credentials are configured. No real money is transferred.</p>
      <button class="primary-button" type="submit">Confirm cashout</button>
    </form>
  </section>`;
  document.body.appendChild(overlay);
  $('.payout-close').onclick=()=>overlay.remove();
  overlay.onclick=(event)=>{if(event.target===overlay)overlay.remove()};
  $('#payoutForm').onsubmit=async(event)=>{
    event.preventDefault();
    const data=new FormData(event.currentTarget);const amount=Number(data.get('amount'));
    if(amount<10||amount>earnedTotal())return toast('Enter a valid cashout amount');
    try{
      const response=await fetch('/api/payouts',{method:'POST',headers:{'Content-Type':'application/json'},credentials:'include',body:JSON.stringify({amount,holder:data.get('holder').trim(),paypalEmail:data.get('paypalEmail').trim()})});
      const result=await response.json();if(!response.ok)throw new Error(result.error||'Cashout failed');
      saved.payout={holder:data.get('holder').trim(),paypalEmail:data.get('paypalEmail').trim()};saved.cashouts=saved.cashouts||[];saved.cashouts.push({amount,provider:'PayPal',paypalEmail:saved.payout.paypalEmail,status:result.status,completedAt:new Date().toISOString()});saved.lastCashout=amount;localStorage.setItem('brightkit',JSON.stringify(saved));overlay.remove();moneyView();toast(result.status==='completed'?`$${amount.toFixed(2)} cashed out via PayPal`:'PayPal payout submitted');
    }catch(error){toast(error.message)}
  };
}

function contentView(){container.innerHTML=`<div><div class="card-head"><div><p class="eyebrow">CONTENT PIPELINE</p><h2 style="font-family:'DM Serif Display';font-size:32px;font-weight:400">Create this week</h2></div><button class="icon-button" id="addPost">+</button></div><div class="content-grid"><article class="content-post"><small>Draft · Instagram</small><h3>3 ways to reset your week</h3><span>Due Friday</span></article><article class="content-post"><small>Idea · Newsletter</small><h3>The 1% improvement system</h3><span>Planning</span></article><article class="content-post"><small>Published · Blog</small><h3>What I learned in 2026</h3><span>View analytics →</span></article></div></div>`;$('#addPost').onclick=()=>toast('New content idea created')}

function toast(message){const el=$('#toast');el.textContent=message;el.classList.add('show');setTimeout(()=>el.classList.remove('show'),2200)}
function bindTasks(tasks){$$('[data-task]').forEach(btn=>btn.onclick=()=>{tasks[+btn.dataset.task].done=!tasks[+btn.dataset.task].done;saved.tasks=tasks;localStorage.setItem('brightkit',JSON.stringify(saved));todayView();toast('Task updated')})}
function setView(view){title.textContent=viewTitles[view];$$('[data-view]').forEach(b=>b.classList.toggle('active',b.dataset.view===view));({today:todayView,life:lifeView,money:moneyView,content:contentView}[view]())}
$$('[data-view]').forEach(b=>b.onclick=()=>setView(b.dataset.view));
$('#themeButton').onclick=()=>{document.body.classList.toggle('dark');saved.theme=document.body.classList.contains('dark')?'dark':'';localStorage.setItem('brightkit',JSON.stringify(saved));};
$('.mobile-menu').onclick=()=>toast('Use the navigation bar below');
if(saved.theme==='dark')document.body.classList.add('dark');
setView('today');

const profile=saved.profile||null;

function openOnboarding(){
  if(profile) return;
  const overlay=document.createElement('div');
  overlay.className='onboarding';
  overlay.innerHTML=`<section class="onboarding-card" role="dialog" aria-modal="true" aria-labelledby="onboardingTitle">
    <div class="onboarding-brand"><img src="brightkit-logo.svg" alt="" /><span>BrightHope</span></div>
    <p class="eyebrow">WELCOME BONUS · $10</p>
    <h2 id="onboardingTitle">Let’s get you earning.</h2>
    <p class="onboarding-copy">Tell us a little about yourself so we can personalize your earning tasks.</p>
    <form id="onboardingForm">
      <label>Full name<input name="name" type="text" autocomplete="name" placeholder="Alex Morgan" required /></label>
      <label>Email address<input name="email" type="email" autocomplete="email" placeholder="alex@example.com" required /></label>
      <label>Password<input name="password" type="password" autocomplete="new-password" minlength="8" placeholder="At least 8 characters" required /></label>
      <div class="form-row"><label>Country<select name="country" required><option value="">Select country</option><option>United States</option><option>United Kingdom</option><option>Canada</option><option>Australia</option><option>India</option><option>Philippines</option><option>Other</option></select></label><label>Age<input name="age" type="number" min="16" max="100" placeholder="25" required /></label></div>
      <fieldset><legend>What can you do?</legend><div class="interest-grid"><label><input type="checkbox" name="skills" value="Surveys" /> Surveys</label><label><input type="checkbox" name="skills" value="Photography" /> Photography</label><label><input type="checkbox" name="skills" value="Writing" /> Writing</label><label><input type="checkbox" name="skills" value="Testing" /> Testing</label></div></fieldset>
      <button class="primary-button" type="submit">Start earning · $10 bonus</button>
    </form>
  </section>`;
  document.body.appendChild(overlay);
  $('#onboardingForm').onsubmit=async(event)=>{
    event.preventDefault();
    const data=new FormData(event.currentTarget);
    const payload={name:data.get('name').trim(),email:data.get('email').trim(),password:data.get('password'),country:data.get('country'),age:data.get('age'),skills:data.getAll('skills')};
    try{
      const response=await fetch('/api/signup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),credentials:'include'});
      const result=await response.json();
      if(!response.ok)throw new Error(result.error||'Registration failed');
      saved.profile={name:payload.name,email:payload.email,country:payload.country,age:payload.age,skills:payload.skills};
      localStorage.setItem('brightkit',JSON.stringify(saved));
      applyProfile();overlay.remove();toast('Welcome! Your $10 bonus is ready');
    }catch(error){toast(error.message)}
  };
}

function applyProfile(){
  if(!saved.profile) return;
  const name=saved.profile.name;
  const first=name.split(' ')[0]||name;
  title.textContent=`Good morning, ${first}.`;
  viewTitles.today=`Good morning, ${first}.`;
  $('.sidebar-footer strong').textContent=name;
  $('.mini-avatar').textContent=name.split(' ').map(part=>part[0]).join('').slice(0,2).toUpperCase();
}

applyProfile();
openOnboarding();
