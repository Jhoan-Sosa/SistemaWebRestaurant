import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams, HttpResponse } from '@angular/common/http';
import { Observable } from 'rxjs';
import { FormatoExportacion, ParametrosReporte, Reporte, ReporteCatalogo } from '../models/reportes.models';

/** RF-10 (backend: reportes_rutas.py): catálogo, vista JSON y descarga PDF/Excel. Sólo GET con sesión. */
@Injectable({ providedIn: 'root' })
export class ReportesService {
  private http = inject(HttpClient);

  private params(p: ParametrosReporte, formato?: FormatoExportacion): HttpParams {
    let params = new HttpParams();
    for (const [k, v] of Object.entries(p)) if (v !== undefined && v !== null && v !== '') params = params.set(k, String(v));
    return formato ? params.set('formato', formato) : params;
  }

  catalogo(): Observable<ReporteCatalogo[]> {
    return this.http.get<ReporteCatalogo[]>('/api/reportes', { withCredentials: true });
  }

  generar(tipo: string, p: ParametrosReporte): Observable<Reporte> {
    return this.http.get<Reporte>(`/api/reportes/${tipo}`, { params: this.params(p), withCredentials: true });
  }

  exportar(tipo: string, p: ParametrosReporte, formato: FormatoExportacion): Observable<HttpResponse<Blob>> {
    return this.http.get(`/api/reportes/${tipo}`, {
      params: this.params(p, formato), withCredentials: true, responseType: 'blob', observe: 'response',
    });
  }

  /** Dispara la descarga del archivo en el navegador. */
  descargar(resp: HttpResponse<Blob>, nombrePorDefecto: string): void {
    const disposicion = resp.headers.get('Content-Disposition') ?? '';
    const nombre = /filename="?([^";]+)"?/.exec(disposicion)?.[1] ?? nombrePorDefecto;
    const url = URL.createObjectURL(resp.body!);
    const a = document.createElement('a');
    a.href = url;
    a.download = nombre;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
