import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';

export interface InputFile {
  name: string;
  present: boolean;
  size: number;
}

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly base = '/api';

  constructor(private http: HttpClient) {}

  summary() { return this.http.get<any>(`${this.base}/summary`); }
  inputs() { return this.http.get<InputFile[]>(`${this.base}/insumos`); }
  alerts() { return this.http.get<any[]>(`${this.base}/alerts`); }
  changes() { return this.http.get<any[]>(`${this.base}/changes/latest`); }
  masters(entity: string, q = '') {
    return this.http.get<any[]>(`${this.base}/masters/${entity}`, { params: q ? { q } : {} });
  }
  createMaster(entity: string, body: any) {
    return this.http.post<any>(`${this.base}/masters/${entity}`, body);
  }
  updateMaster(entity: string, body: any) {
    return this.http.put<any>(`${this.base}/masters/${entity}`, body);
  }
  deleteMaster(entity: string, key: string) {
    return this.http.delete<any>(`${this.base}/masters/${entity}`, { params: { key } });
  }
  export(entity: string) {
    return this.http.get(`${this.base}/export/${entity}`, { responseType: 'blob' });
  }
  upload(filename: string, file: File) {
    const body = new FormData();
    body.append('file', file);
    return this.http.post<any>(`${this.base}/insumos/${encodeURIComponent(filename)}`, body);
  }
}
