import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';

import '../core/notices.dart';
import '../core/theme.dart';
import '../core/time.dart';
import '../data/notices_store.dart';
import '../widgets/empty_message.dart';
import '../widgets/page_header.dart';
import '../widgets/skeleton.dart';
import '../widgets/sync_strip.dart';

class NoticesPage extends StatelessWidget {
  const NoticesPage({
    super.key,
    required this.store,
    required this.onOpen,
    required this.account,
  });

  final NoticesStore store;
  final void Function(Notice notice) onOpen;
  final Widget account;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: store,
    builder: (context, _) => Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        PageHeader(
          title: 'Avisos',
          actions: [
            if (store.unread > 0)
              IconButton(
                tooltip: 'Marcar todos como leídos',
                onPressed: store.markAllRead,
                icon: const Icon(LucideIcons.checkCheck),
              ),
            account,
          ],
        ),
        SyncStrip(store: store),
        Expanded(
          child: RefreshIndicator(
            onRefresh: store.refresh,
            color: Nexus.text,
            backgroundColor: Nexus.raised,
            child: _list(),
          ),
        ),
      ],
    ),
  );

  Widget _list() {
    final notices = store.notices;
    if (notices.isEmpty) {
      if (store.loadedOnce) {
        return const EmptyMessage(
          'No hay avisos. Aquí llega uno por cada cambio en tus órdenes e '
          'incidentes.',
          icon: LucideIcons.bell,
        );
      }
      return store.error == null
          ? const ListSkeleton()
          : EmptyMessage(
              store.error!,
              icon: LucideIcons.cloudOff,
              onRetry: store.refresh,
            );
    }
    return ListView.builder(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.only(bottom: 24),
      itemCount: notices.length + (store.hasOlder ? 1 : 0),
      itemBuilder: (_, index) {
        if (index == notices.length) {
          return Padding(
            padding: const EdgeInsets.fromLTRB(
              Space.gutter,
              16,
              Space.gutter,
              0,
            ),
            child: OutlinedButton(
              onPressed: store.loadOlder,
              child: const Text('Cargar más antiguos'),
            ),
          );
        }
        final notice = notices[index];
        final day = dayLabel(notice.createdAt);
        final first =
            index == 0 || dayLabel(notices[index - 1].createdAt) != day;
        return Column(
          key: ValueKey(notice.id),
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (first)
              Padding(
                padding: EdgeInsets.fromLTRB(
                  Space.gutter,
                  index == 0 ? 4 : 20,
                  Space.gutter,
                  6,
                ),
                child: Semantics(
                  header: true,
                  child: Text(day, style: Type.section),
                ),
              )
            else
              const Divider(
                height: 1,
                indent: Space.gutter + 52,
                color: Nexus.line,
              ),
            _NoticeRow(notice: notice, onTap: () => onOpen(notice)),
          ],
        );
      },
    );
  }
}

class _NoticeRow extends StatelessWidget {
  const _NoticeRow({required this.notice, required this.onTap});

  final Notice notice;
  final VoidCallback onTap;

  (IconData, Color) get _look => switch (notice.eventType) {
    'orden.creada' => (LucideIcons.clipboardList, Nexus.info),
    'orden.entregada' => (LucideIcons.badgeCheck, Nexus.ok),
    'orden.corregida' => (LucideIcons.pencil, Nexus.idle),
    'incidente.reportado' => (LucideIcons.triangleAlert, Nexus.bad),
    'incidente.derivado' => (LucideIcons.wrench, Nexus.working),
    'incidente.diagnostico-agregado' => (
      LucideIcons.stethoscope,
      Nexus.working,
    ),
    _ => (
      notice.isOrder ? LucideIcons.clipboardList : LucideIcons.triangleAlert,
      Nexus.idle,
    ),
  };

  @override
  Widget build(BuildContext context) {
    final (icon, color) = _look;
    return Semantics(
      label: notice.read ? null : 'Sin leer',
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(
            horizontal: Space.gutter,
            vertical: 14,
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                width: 40,
                height: 40,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  color: color.withValues(alpha: .15),
                  borderRadius: BorderRadius.circular(Corner.control),
                ),
                child: Icon(icon, size: 20, color: color),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      notice.title,
                      style: notice.read
                          ? Type.body
                          : Type.strong.copyWith(fontWeight: FontWeight.w600),
                    ),
                    Text(notice.body, style: Type.muted),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(clockTime(notice.createdAt), style: Type.muted),
                  const SizedBox(height: 6),
                  if (!notice.read)
                    const CircleAvatar(
                      radius: 4.5,
                      backgroundColor: Nexus.accent,
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
