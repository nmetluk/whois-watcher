import {beforeEach,expect,it,vi} from 'vitest';
import {fetchPortfolioCsv,saveCsv,uploadPortfolio} from './transfer';
const summary={ok:true,added:1,added_pending:1,already_tracked:1,limit_reached:1,invalid:1,duplicates_in_file:1,imported:3,total:6,errors:[]};
beforeEach(()=>{vi.stubGlobal('fetch',vi.fn());vi.stubGlobal('Telegram',{WebApp:{initData:'test-init-data'}});});
it('sends a real File as multipart with auth and no manual boundary',async()=>{
 const file=new File(['\ufeffdomain,note\nпример.рф,"note\nexample.com"'],'my.csv',{type:'text/csv'});
 vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify(summary),{status:200}));
 expect(await uploadPortfolio(file)).toEqual(summary);
 const [url,init]=vi.mocked(fetch).mock.calls[0];expect(url).toBe('/api/webapp/import');
 const form=init!.body as FormData;expect(form).toBeInstanceOf(FormData);const sent=form.get('file') as File;expect(sent.name).toBe('my.csv');expect(sent.size).toBe(file.size);
 const bytes=await new Promise<ArrayBuffer>((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result as ArrayBuffer);reader.onerror=reject;reader.readAsArrayBuffer(sent);});
 expect(new TextDecoder().decode(bytes)).toContain('пример.рф');
 expect(init!.headers).toMatchObject({'X-Telegram-Init-Data':'test-init-data'});expect(init!.headers).not.toHaveProperty('Content-Type');
});
it('fetches real CSV bytes and filename with authenticated GET',async()=>{
 const body=new TextEncoder().encode('\ufeffdomain,note\nexample.com,"x,y"\n');
 vi.mocked(fetch).mockResolvedValue(new Response(body,{headers:{'Content-Type':'text/csv; charset=utf-8','Content-Disposition':'attachment; filename="domains_2026-12-09.csv"'}}));
 const result=await fetchPortfolioCsv();expect(result.filename).toBe('domains_2026-12-09.csv');expect(Array.from(new Uint8Array(await result.blob.arrayBuffer()))).toEqual(Array.from(body));
 expect(fetch).toHaveBeenCalledWith('/api/webapp/export',expect.objectContaining({headers:expect.objectContaining({'X-Telegram-Init-Data':'test-init-data'})}));
 const create=vi.fn(()=> 'blob:test'),revoke=vi.fn();vi.stubGlobal('URL',Object.assign(URL,{createObjectURL:create,revokeObjectURL:revoke}));
 const click=vi.spyOn(HTMLAnchorElement.prototype,'click').mockImplementation(function(this:HTMLAnchorElement){expect(this.download).toBe(result.filename);expect(this.href).toBe('blob:test');});
 saveCsv(result.blob,result.filename);expect(create).toHaveBeenCalledWith(result.blob);expect(click).toHaveBeenCalledTimes(1);click.mockRestore();
});
it('rejects broken summary and attachments instead of inventing success',async()=>{
 vi.mocked(fetch).mockResolvedValueOnce(new Response(JSON.stringify({...summary,imported:99})));await expect(uploadPortfolio(new File(['x'],'a.txt'))).rejects.toThrow('invalid_response');
 vi.mocked(fetch).mockResolvedValueOnce(new Response('not csv',{headers:{'Content-Type':'text/html'}}));await expect(fetchPortfolioCsv()).rejects.toThrow('invalid_response');
});
