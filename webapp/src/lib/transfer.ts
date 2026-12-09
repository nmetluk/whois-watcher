import { requestResponse } from './api';
export const IMPORT_MAX_BYTES = 5 * 1024 * 1024;
export type ImportSummary = {ok:true; added:number; added_pending:number; already_tracked:number; limit_reached:number; invalid:number; duplicates_in_file:number; imported:number; total:number; errors:Array<{position:number;domain:string;code:string}>};
export async function uploadPortfolio(file: File): Promise<ImportSummary> {
  const form = new FormData(); form.append('file',file);
  const response = await requestResponse('/import',{method:'POST',body:form});
  const result = await response.json() as ImportSummary;
  const keys = ['added','added_pending','already_tracked','limit_reached','invalid','duplicates_in_file','imported','total'] as const;
  if (result?.ok !== true || !Array.isArray(result.errors) || keys.some(k=>!Number.isInteger(result[k]) || result[k]<0)
      || result.imported !== result.added+result.added_pending+result.already_tracked
      || result.total !== result.imported+result.limit_reached+result.invalid+result.duplicates_in_file) throw new Error('invalid_response');
  return result;
}
export async function fetchPortfolioCsv() {
  const response = await requestResponse('/export');
  const filename = response.headers.get('Content-Disposition')?.match(/filename="(domains_\d{4}-\d{2}-\d{2}\.csv)"/)?.[1];
  if (!filename || !response.headers.get('Content-Type')?.toLowerCase().startsWith('text/csv')) throw new Error('invalid_response');
  return {blob:await response.blob(),filename};
}
export function saveCsv(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a'); link.href=url; link.download=filename;
  try { document.body.appendChild(link); link.click(); }
  catch (error) { URL.revokeObjectURL(url); throw error; }
  finally { link.remove(); }
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}
