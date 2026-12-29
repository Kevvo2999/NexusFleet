import { HttpClient, HttpEventType } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom, lastValueFrom, tap } from 'rxjs';

export interface Evidence {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  status: 'PENDING' | 'READY';
  created_at: string;
  download_url: string | null;
}

interface Announced {
  evidence: Evidence;
  /** Nulo si la empresa ya tenía ese mismo archivo. */
  upload: { url: string; headers: Record<string, string> } | null;
}

const TYPES: Record<string, string> = {
  jpg: 'image/jpeg',
  jpeg: 'image/jpeg',
  png: 'image/png',
  webp: 'image/webp',
  heic: 'image/heic',
  mp4: 'video/mp4',
  mov: 'video/quicktime',
};
const MAX_BYTES = 50 * 1024 * 1024;

export const EVIDENCE_ACCEPT = Object.keys(TYPES)
  .map((extension) => `.${extension}`)
  .join(',');

/** Motivo por el que no se puede subir, o vacío. */
export function rejectReason(file: File): string {
  if (!window.isSecureContext) {
    return 'El navegador solo permite subir archivos desde https o desde localhost.';
  }
  if (!contentType(file)) return 'Solo se admiten fotos JPG, PNG, WEBP o HEIC y videos MP4 o MOV.';
  if (file.size === 0) return 'El archivo está vacío.';
  if (file.size > MAX_BYTES) return 'El archivo supera los 50 MB.';
  return '';
}

// Por la extensión: Windows no siempre informa el tipo de los HEIC.
const contentType = (file: File) => TYPES[file.name.split('.').at(-1)?.toLowerCase() ?? ''];

@Injectable({ providedIn: 'root' })
export class EvidenceUploader {
  private readonly http = inject(HttpClient);

  /** Anuncia el archivo, lo sube directo a MinIO y confirma. */
  async upload(
    incidentId: string,
    file: File,
    progress: (fraction: number) => void,
  ): Promise<void> {
    const url = `/v1/incidentes/${incidentId}/evidencias`;
    const { evidence, upload } = await firstValueFrom(
      this.http.post<Announced>(url, {
        sha256: await sha256(file),
        filename: file.name.slice(-160),
        content_type: contentType(file),
        size_bytes: file.size,
      }),
    );
    if (!upload) return;
    await lastValueFrom(
      this.http
        .put(upload.url, file, {
          headers: upload.headers,
          reportProgress: true,
          observe: 'events',
          responseType: 'text',
        })
        .pipe(
          tap((event) => {
            if (event.type === HttpEventType.UploadProgress) progress(event.loaded / file.size);
          }),
        ),
    );
    await firstValueFrom(this.http.post(`${url}/${evidence.id}/confirmacion`, null));
  }
}

async function sha256(file: File): Promise<string> {
  const hash = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
  return [...new Uint8Array(hash)].map((byte) => byte.toString(16).padStart(2, '0')).join('');
}
