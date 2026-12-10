import { portfolioPage, trackedItem } from './test/portfolio';
import { beforeEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import App from './App';
import { fetchPortfolio, fetchSettings, fetchDomain, fetchDomainSettings, fetchDashboard } from './lib/api';
import { fetchGroups } from './lib/groups';
import { messages as ru } from './locales/ru';
import { messages as en } from './locales/en';
import { userSettings } from './test/settings';
vi.mock('./lib/api', async original => ({...await original<typeof import('./lib/api')>(), fetchPortfolio:vi.fn(),fetchSettings:vi.fn(),fetchDomain:vi.fn(),fetchDomainSettings:vi.fn(),fetchDashboard:vi.fn()}));
vi.mock('./lib/groups', async original => ({...await original<typeof import('./lib/groups')>(),fetchGroups:vi.fn()}));
const domain = (id:number) => trackedItem(id);
function deferred<T>() { let resolve!:(value:T)=>void, reject!:(error:unknown)=>void; const promise=new Promise<T>((a,b)=>{resolve=a;reject=b;}); return {promise,resolve,reject}; }
beforeEach(()=>{
 vi.stubGlobal('Telegram',undefined);
 vi.mocked(fetchGroups).mockReset().mockResolvedValue([]);
 vi.mocked(fetchSettings).mockReset().mockResolvedValue(userSettings());
 vi.mocked(fetchDomain).mockReset().mockImplementation(async id=>domain(Number(id)));
 vi.mocked(fetchDomainSettings).mockReset().mockRejectedValue(new Error('not loaded'));
 vi.mocked(fetchPortfolio).mockReset().mockImplementation(async p=>portfolioPage([domain((p?.offset??0)+1)],251,p));
 vi.mocked(fetchDashboard).mockReset().mockResolvedValue({avgHealth:50,totalDomains:251,withExpiry:251,withoutExpiry:0,expired:0,expiring7:1,expiring30:3,sslNear:4,noDmarc:5,silentWhois:0,wishlistCount:0,renewalBudget:null,distribution:{'0-30':3,'30-90':0,'90+':248,expired:0,nodata:0},topRisks:[]});
});
it.each(['ru','en'] as const)('pages beyond 200, search/filter/sort/reset and card/back retain view/scroll in %s',async lang=>{
 const m=lang==='ru'?ru:en;vi.mocked(fetchSettings).mockResolvedValue({...userSettings(),language:lang});
 render(<App/>);await screen.findByText('page-1.com');await screen.findByLabelText(m.portfolioSearch);
 for(let i=1;i<=4;i++){fireEvent.click(screen.getByRole('button',{name:m.portfolioNext}));await screen.findByText(`page-${50*i+1}.com`);}
 expect(fetchPortfolio).toHaveBeenLastCalledWith(expect.objectContaining({offset:200,limit:50}));
 fireEvent.change(screen.getByLabelText(m.portfolioSearch),{target:{value:'needle'}});await screen.findByText('page-1.com');
 expect(fetchPortfolio).toHaveBeenLastCalledWith(expect.objectContaining({q:'needle',offset:0}));
 fireEvent.click(screen.getByRole('button',{name:m.portfolioFilters[2]}));await screen.findByText('page-1.com');
 fireEvent.change(screen.getByLabelText(m.portfolioSort),{target:{value:'health'}});await waitFor(()=>expect(fetchPortfolio).toHaveBeenLastCalledWith(expect.objectContaining({q:'needle',filter:'crit',sort:'health',offset:0})));
 fireEvent.click(screen.getByRole('button',{name:m.portfolioNext}));await screen.findByText('page-51.com');
 const body=document.querySelector('.tg-body') as HTMLElement;body.scrollTop=370;
 fireEvent.click(screen.getByText('page-51.com'));await waitFor(()=>expect(fetchDomain).toHaveBeenCalledWith(51));
 fireEvent.click(screen.getByRole('button',{name:m.back}));await screen.findByText('page-51.com');
 await waitFor(()=>expect(body.scrollTop).toBe(370));
 expect(fetchPortfolio).toHaveBeenLastCalledWith(expect.objectContaining({q:'needle',filter:'crit',sort:'health',offset:50}));
});
it.each(['ru','en'] as const)('dashboard links reset group/page/query and use real filters in %s',async lang=>{
 const m=lang==='ru'?ru:en;vi.mocked(fetchSettings).mockResolvedValue({...userSettings(),language:lang});
 render(<App/>);await screen.findByText('page-1.com');await screen.findByLabelText(m.portfolioSearch);
 fireEvent.change(screen.getByLabelText(m.portfolioSearch),{target:{value:'old'}});await screen.findByText('page-1.com');
 for(const [label,filter] of [[m.dashboardAll,'all'],[m.dashboardSoon,'soon'],[m.dashboardSSL,'ssl_near'],[m.dashboardDmarc,'no_dmarc']]){
  fireEvent.click(screen.getByRole('button',{name:m.tabDashboard}));fireEvent.click(await screen.findByRole('button',{name:label+' '+({all:251,soon:3,ssl_near:4,no_dmarc:5}[filter as 'all'])}));
  await screen.findByText('page-1.com');expect(fetchPortfolio).toHaveBeenLastCalledWith(expect.objectContaining({filter,q:'',offset:0,group:undefined}));
 }
});
it('ignores late old success and errors, distinguishes error/retry/no matches',async()=>{
 const old=deferred<Awaited<ReturnType<typeof fetchPortfolio>>>(),fail=deferred<Awaited<ReturnType<typeof fetchPortfolio>>>();
 vi.mocked(fetchPortfolio).mockImplementation(async p=>p?.q==='old'?old.promise:p?.q==='fail'?fail.promise:portfolioPage([domain(1)],1,p));
 render(<App/>);await screen.findByText('page-1.com');
 const search=screen.getByLabelText(ru.portfolioSearch);
 fireEvent.change(search,{target:{value:'old'}});fireEvent.change(search,{target:{value:'fail'}});fireEvent.change(search,{target:{value:'new'}});
 await screen.findByText('page-1.com');await act(async()=>{old.resolve(portfolioPage([domain(999)],1));fail.reject(Object.assign(new Error('late'),{status:404}));});
 expect(screen.queryByText('page-999.com')).toBeNull();expect(screen.queryByRole('alert')).toBeNull();
 vi.mocked(fetchPortfolio).mockRejectedValueOnce(new Error('current failure'));
 fireEvent.change(search,{target:{value:'broken'}});await screen.findByRole('alert');expect(screen.queryByText(ru.portfolioNoMatches)).toBeNull();
 vi.mocked(fetchPortfolio).mockResolvedValue(portfolioPage());fireEvent.click(screen.getByRole('button',{name:ru.groupRetry}));await screen.findByText(ru.portfolioNoMatches);
 fireEvent.click(screen.getByRole('button',{name:ru.portfolioReset}));await screen.findByText(ru.portfolioEmpty);
 expect(fetchPortfolio).toHaveBeenLastCalledWith(expect.objectContaining({q:'',filter:'all',offset:0}));
});
it('recounts an emptied last page after a card mutation and moves to the valid page',async()=>{
 let total=51;vi.mocked(fetchPortfolio).mockImplementation(async p=>portfolioPage((p?.offset??0)>=total?[]:[domain((p?.offset??0)+1)],total,p));
 render(<App/>);await screen.findByText('page-1.com');fireEvent.click(screen.getByRole('button',{name:ru.portfolioNext}));await screen.findByText('page-51.com');
 fireEvent.click(screen.getByText('page-51.com'));await waitFor(()=>expect(fetchDomain).toHaveBeenCalled());total=50;
 fireEvent.click(screen.getByRole('button',{name:ru.back}));await screen.findByText('page-1.com');
 expect(fetchPortfolio).toHaveBeenLastCalledWith(expect.objectContaining({offset:0}));expect(screen.getByRole('button',{name:ru.portfolioNext}).hasAttribute('disabled')).toBe(true);
});
it('clears group/page on dashboard navigation and ignores a late group 404',async()=>{
 const group={id:10,name:'Scoped portfolio',kind:'client' as const,count:251,color:null,icon:null};
 vi.mocked(fetchGroups).mockResolvedValue([group]);
 render(<App/>);await screen.findByText('page-1.com');
 fireEvent.click(screen.getByRole('button',{name:ru.tabMore}));fireEvent.click(screen.getByRole('button',{name:new RegExp(ru.groupsLabel)}));
 fireEvent.click(await screen.findByRole('button',{name:ru.groupOpen}));await screen.findByText('page-1.com');
 fireEvent.click(screen.getByRole('button',{name:ru.portfolioNext}));await screen.findByText('page-51.com');
 const stale=deferred<Awaited<ReturnType<typeof fetchPortfolio>>>();vi.mocked(fetchPortfolio).mockImplementation(async p=>p?.group?stale.promise:portfolioPage([domain(1)],251,p));
 fireEvent.change(screen.getByLabelText(ru.portfolioSearch),{target:{value:'old'}});
 fireEvent.click(screen.getByRole('button',{name:ru.groupRemoveFilter}));await screen.findByText('page-1.com');
 await act(async()=>stale.reject(Object.assign(new Error('old missing'),{status:404})));
 expect(screen.queryByText(ru.groupMissing)).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:ru.tabDashboard}));fireEvent.click(await screen.findByRole('button',{name:ru.dashboardSSL+' 4'}));await screen.findByText('page-1.com');
 expect(fetchPortfolio).toHaveBeenLastCalledWith(expect.objectContaining({filter:'ssl_near',group:undefined,q:'',offset:0}));
});
