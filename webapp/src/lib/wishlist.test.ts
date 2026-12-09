import {beforeEach,expect,it,vi} from 'vitest';
import {addWish,fetchWishlist,removeWish} from './wishlist';
beforeEach(()=>vi.stubGlobal('fetch',vi.fn()));
const respond=(body:unknown,status=200)=>vi.mocked(fetch).mockResolvedValueOnce({ok:status<300,status,json:async()=>body} as Response);
it('uses real write endpoints and encodes the domain path',async()=>{
  respond({ok:true,domain:'xn--e1afmkfd.xn--p1ai',status:'added'},201);await addWish('пример.рф');expect(fetch).toHaveBeenLastCalledWith('/api/webapp/wishlist',expect.objectContaining({method:'POST',body:JSON.stringify({domain:'пример.рф'})}));
  respond({ok:true,domain:'xn--e1afmkfd.xn--p1ai',removed:false});await removeWish('пример.рф');expect(fetch).toHaveBeenLastCalledWith('/api/webapp/wishlist/'+encodeURIComponent('пример.рф'),expect.objectContaining({method:'DELETE'}));
});
it('uses bounded pages and rejects malformed DTOs',async()=>{
  respond({items:[],total:205,limit:50,offset:200});expect((await fetchWishlist(200)).total).toBe(205);
  expect(fetch).toHaveBeenLastCalledWith('/api/webapp/wishlist?limit=50&offset=200',expect.anything());
  respond({items:[],total:1});await expect(fetchWishlist()).rejects.toThrow('invalid_response');
  respond({ok:true,domain:'example.com'});await expect(addWish('example.com')).rejects.toThrow('invalid_response');
});
