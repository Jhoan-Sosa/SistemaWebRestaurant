import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'app-modulo',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="tarjeta vacia" *ngIf="titulo">
      <h3>{{ titulo }}</h3>
      <p>{{ mensaje }}</p>
    </div>
  `,
})
export class ModuloComponent implements OnInit {
  private api   = inject(ApiService);
  private route = inject(ActivatedRoute);

  titulo  = '';
  mensaje = '';

  async ngOnInit() {
    const nombre = this.route.snapshot.paramMap.get('nombre') ?? '';
    try {
      const data   = await firstValueFrom(this.api.getModulo(nombre));
      this.titulo  = data.titulo;
      this.mensaje = data.mensaje;
    } catch {
      this.titulo  = 'Módulo no encontrado';
      this.mensaje = 'El módulo solicitado no existe.';
    }
  }
}
