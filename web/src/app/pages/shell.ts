import { httpResource } from '@angular/common/http';
import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

import { Organization, ROLE_LABELS, User } from '../core/models';
import { Session } from '../core/session';

/** Marco común de las páginas con sesión iniciada. */
@Component({
  selector: 'app-shell',
  imports: [RouterLink, RouterLinkActive, RouterOutlet],
  templateUrl: './shell.html',
  styleUrl: './shell.css',
})
export class Shell {
  protected readonly session = inject(Session);
  protected readonly user = httpResource<User>(() => '/v1/usuarios/yo');
  protected readonly organization = httpResource<Organization>(() => '/v1/organizaciones/mia');
  protected readonly roles = ROLE_LABELS;
}
