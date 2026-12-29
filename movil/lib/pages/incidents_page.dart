import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';

import '../core/incidents.dart';
import '../core/theme.dart';
import '../core/time.dart';
import '../data/incidents_store.dart';
import '../widgets/empty_message.dart';
import '../widgets/page_header.dart';
import '../widgets/panel.dart';
import '../widgets/plate.dart';
import '../widgets/segments.dart';
import '../widgets/severity_label.dart';
import '../widgets/skeleton.dart';
import '../widgets/status_pill.dart';
import '../widgets/sync_strip.dart';
import 'incident_page.dart';

class IncidentsPage extends StatefulWidget {
  const IncidentsPage({super.key, required this.store, required this.account});

  final IncidentsStore store;
  final Widget account;

  @override
  State<IncidentsPage> createState() => _IncidentsPageState();
}

class _IncidentsPageState extends State<IncidentsPage> {
  IncidentsStore get _store => widget.store;
  bool _open = true;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      PageHeader(title: 'Incidentes', actions: [widget.account]),
      SyncStrip(store: _store),
      Expanded(
        child: ListenableBuilder(
          listenable: _store,
          builder: (context, _) => _content(),
        ),
      ),
    ],
  );

  Widget _content() {
    final reports = _store.newReports;
    final all = _store.incidents;
    final open = all.where((incident) => incident.status.isOpen).toList();
    final attended = all.where((incident) => !incident.status.isOpen).toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Segments(
          items: [
            ('Abiertos', open.length + reports.length),
            ('Atendidos', attended.length),
          ],
          selected: _open ? 0 : 1,
          onSelected: (index) => setState(() => _open = index == 0),
        ),
        Expanded(
          child: RefreshIndicator(
            onRefresh: _store.refresh,
            color: Nexus.text,
            backgroundColor: Nexus.raised,
            child: AnimatedSwitcher(
              duration: Motion.state(context),
              child: KeyedSubtree(
                key: ValueKey(_open),
                child: _list(
                  _open ? reports : const [],
                  _open ? open : attended,
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _list(List<IncidentTask> reports, List<Incident> incidents) {
    if (!_store.loadedOnce && !_store.hasCache && reports.isEmpty) {
      return _store.error == null
          ? const ListSkeleton()
          : EmptyMessage(
              _store.error!,
              icon: LucideIcons.cloudOff,
              onRetry: _store.refresh,
            );
    }
    final total = reports.length + incidents.length;
    if (total == 0) {
      return EmptyMessage(
        _open
            ? 'No hay incidentes abiertos. Para reportar uno, abre la orden '
                  'del vehículo.'
            : 'Todavía no hay incidentes atendidos.',
        icon: LucideIcons.triangleAlert,
      );
    }
    return ListView.separated(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(Space.gutter, 0, Space.gutter, 24),
      itemCount: total,
      separatorBuilder: (_, _) => const SizedBox(height: 12),
      itemBuilder: (_, index) => index < reports.length
          ? _report(reports[index])
          : _incident(incidents[index - reports.length]),
    );
  }

  Widget _report(IncidentTask report) => _IncidentCard(
    key: ValueKey(report.key),
    plate: report.plate,
    title: report.title,
    severity: report.severity,
    status: IncidentStatus.reported,
    when: 'Por enviar',
    waiting: true,
  );

  Widget _incident(Incident incident) => _IncidentCard(
    key: ValueKey(incident.id),
    plate: incident.plate,
    title: incident.title,
    severity: incident.severity,
    status: incident.status,
    when: switch (_store.filesWaiting(incident.id)) {
      > 0 => 'Archivos por subir',
      _ when _store.isWaiting(incident.id) => 'Por enviar',
      _ => timeAgo(incident.createdAt),
    },
    waiting: _store.isWaiting(incident.id),
    onTap: () => Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => IncidentPage(store: _store, id: incident.id),
      ),
    ),
  );
}

class _IncidentCard extends StatelessWidget {
  const _IncidentCard({
    super.key,
    required this.plate,
    required this.title,
    required this.severity,
    required this.status,
    required this.when,
    required this.waiting,
    this.onTap,
  });

  final String plate;
  final String title;
  final Severity severity;
  final IncidentStatus status;
  final String when;
  final bool waiting;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) => Panel(
    onTap: onTap,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Plate(plate),
            const SizedBox(width: 12),
            Expanded(
              child: Align(
                alignment: Alignment.centerRight,
                child: StatusPill.incident(status),
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        Text(
          title,
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
          style: Type.section,
        ),
        const SizedBox(height: 8),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            SeverityLabel(severity),
            if (waiting) WaitingNote(when) else Text(when, style: Type.muted),
          ],
        ),
      ],
    ),
  );
}
