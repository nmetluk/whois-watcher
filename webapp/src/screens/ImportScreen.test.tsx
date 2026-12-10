import {beforeEach,expect,it,vi} from 'vitest';
import {act,fireEvent,render,screen} from '@testing-library/react';
import {ImportScreen} from './ImportScreen';
import {fetchPortfolioCsv,saveCsv,uploadPortfolio} from '../lib/transfer';
import {setSavedLanguage} from '../locales';
import {messages as ru} from '../locales/ru';
import {messages as en} from '../locales/en';
vi.mock('../lib/transfer',async original=>({...await original<typeof import('../lib/transfer')>(),uploadPortfolio:vi.fn(),fetchPortfolioCsv:vi.fn(),saveCsv:vi.fn()}));
const summary={ok:true as const,added:1,added_pending:2,already_tracked:3,limit_reached:4,invalid:5,duplicates_in_file:6,imported:6,total:21,errors:[]};
beforeEach(()=>{vi.resetAllMocks();vi.mocked(uploadPortfolio).mockResolvedValue(summary);vi.mocked(fetchPortfolioCsv).mockResolvedValue({blob:new Blob(['csv']),filename:'domains_2026-12-09.csv'});});
function choose(label:string,name='a.csv'){const file=new File(['domain,note\nexample.com,note'],name,{type:'text/csv'});fireEvent.change(screen.getByLabelText(label),{target:{files:[file]}});return file;}
it.each(['ru','en'] as const)('uses File, separates all statuses and downloads CSV in %s',async lang=>{
 setSavedLanguage(lang);const m=lang==='ru'?ru:en;render(<ImportScreen/>);const file=choose(m.transferFile);
 fireEvent.click(screen.getByRole('button',{name:m.transferImport}));await screen.findByRole('heading',{name:m.transferResult});expect(uploadPortfolio).toHaveBeenCalledWith(file);
 for(const [label,n] of [[m.transferAdded,1],[m.transferPendingAdded,2],[m.transferExisting,3],[m.transferLimit,4],[m.transferInvalidCount,5],[m.transferDuplicates,6]])expect(screen.getByText(`${label}: ${n}`)).toBeTruthy();
 fireEvent.click(screen.getByRole('button',{name:m.transferExport}));await screen.findByText(m.transferDownloadStarted);expect(saveCsv).toHaveBeenCalledWith(expect.any(Blob),'domains_2026-12-09.csv');
});
it.each(['file_too_large','too_many_records','queue_unavailable','import_failed','malformed_csv'])('keeps the selected File and retries after %s',async code=>{
 vi.mocked(uploadPortfolio).mockRejectedValueOnce(new Error(code));render(<ImportScreen/>);const file=choose(ru.transferFile);fireEvent.click(screen.getByRole('button',{name:ru.transferImport}));await screen.findByRole('alert');expect(screen.queryByRole('heading',{name:ru.transferResult})).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:ru.transferImport}));await screen.findByRole('heading',{name:ru.transferResult});expect(uploadPortfolio).toHaveBeenLastCalledWith(file);
});
it('blocks duplicates and discards a late result for a replaced file',async()=>{
 let finish!:(value:typeof summary)=>void;vi.mocked(uploadPortfolio).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));render(<ImportScreen/>);choose(ru.transferFile);fireEvent.click(screen.getByRole('button',{name:ru.transferImport}));
 const button=screen.getByRole<HTMLButtonElement>('button',{name:ru.transferPending});expect(button.disabled).toBe(true);fireEvent.click(button);expect(uploadPortfolio).toHaveBeenCalledTimes(1);
 choose(ru.transferFile,'new.csv');await act(async()=>finish(summary));expect(screen.queryByRole('heading',{name:ru.transferResult})).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:ru.transferImport}));await screen.findByRole('heading',{name:ru.transferResult});
});
it('shows failure when the download platform refuses and allows retry',async()=>{
 vi.mocked(saveCsv).mockImplementationOnce(()=>{throw new Error('platform refused');});render(<ImportScreen/>);fireEvent.click(screen.getByRole('button',{name:ru.transferExport}));await screen.findByRole('alert');expect(screen.queryByText(ru.transferDownloadStarted)).toBeNull();fireEvent.click(screen.getByRole('button',{name:ru.transferExport}));await screen.findByText(ru.transferDownloadStarted);
});
it.each(['ru','en'] as const)('keeps File and counters unconfirmed after commit_unknown in %s without replay',async lang=>{
 const {ApiError}=await import('../lib/api-error');setSavedLanguage(lang);const m=lang==='ru'?ru:en;
 vi.mocked(uploadPortfolio).mockRejectedValueOnce(new ApiError(503,'commit_unknown',null));
 render(<ImportScreen/>);const file=choose(m.transferFile);fireEvent.click(screen.getByRole('button',{name:m.transferImport}));
 expect((await screen.findByRole('alert')).textContent).toBe(m.commitUnknown);
 expect(screen.queryByRole('heading',{name:m.transferResult})).toBeNull();
 expect(uploadPortfolio).toHaveBeenCalledTimes(1);
 fireEvent.click(screen.getByRole('button',{name:m.transferImport}));await screen.findByRole('heading',{name:m.transferResult});
 expect(uploadPortfolio).toHaveBeenLastCalledWith(file);
});
