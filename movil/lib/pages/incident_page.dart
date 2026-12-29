import 'dart:async';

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
import '../widgets/severity_label.dart';
import '../widgets/sheet.dart';
import '../widgets/slide_action.dart';
import '../widgets/status_pill.dart';
import '../widgets/sync_strip.dart';
import '../widgets/video_view.dart';

class IncidentPage extends StatefulWidget {
  const IncidentPage({super.key, required this.store, required this.id});

  final IncidentsStore store;
  final String id;

  @override
  State<IncidentPage> createState() => _IncidentPageState();
}

class _IncidentPageState extends State<IncidentPage> {
  IncidentsStore get _store => widget.store;

  List<Evidence>? _evidences;
  List<Diagnosis> _diagnoses = const [];
  int? _version;
  Timer? _renew;

  @override
  void initState() {
    super.initState();
    _store.addListener(_reloadIfChanged);
    // Los enlaces de las fotos duran 10 minutos.
    _renew = Timer.periodic(const Duration(minutes: 8), (_) => _load());
    _reloadIfChanged();
  }

  @override
  void dispose() {
    _store.removeListener(_reloadIfChanged);
    _renew?.cancel();
    super.dispose();
  }

  void _reloadIfChanged() {
    final version = _store.incident(widget.id)?.version;
    if (version == _version) return;
    _version = version;
    unawaited(_load());
  }

  Future<void> _load() async {
    try {
      final (evidences, diagnoses) = await (
        _store.evidences(widget.id),
        _store.diagnoses(widget.id),
      ).wait;
      if (!mounted) return;
      setState(() {
        _evidences = evidences;
        _diagnoses = diagnoses;
      });
    } on ParallelWaitError {
      // Sin red: queda lo que ya se veía. La franja avisa la falta de conexión
      // y se vuelve a pedir cuando cambia el incidente.
      _version = null;
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      bottom: false,
      child: ListenableBuilder(
        listenable: _store,
        builder: (context, _) {
          final incident = _store.incident(widget.id);
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              BackHeader(
                title: 'Incidente',
                trailing: incident == null
                    ? null
                    : AnimatedSwitcher(
                        duration: Motion.state(context),
                        child: KeyedSubtree(
                          key: ValueKey(incident.status),
                          child: StatusPill.incident(incident.status),
                        ),
                      ),
              ),
              SyncStrip(store: _store),
              if (incident == null)
                const Expanded(
                  child: EmptyMessage(
                    'Este incidente ya no está disponible.',
                    icon: LucideIcons.triangleAlert,
                  ),
                )
              else ...[
                Expanded(child: _details(incident)),
                if (_store.canAttend && !incident.status.isFinal)
                  _actions(incident),
              ],
            ],
          );
        },
      ),
    ),
  );

  Widget _details(Incident incident) {
    final waitingFiles = _store.filesWaiting(incident.id);
    final newDiagnoses = _store.newDiagnoses(incident.id);
    final evidences = _evidences ?? const <Evidence>[];
    return ListView(
      padding: const EdgeInsets.fromLTRB(
        Space.gutter,
        8,
        Space.gutter,
        Space.section,
      ),
      children: [
        Align(
          alignment: Alignment.centerLeft,
          child: Plate(incident.plate, size: 34),
        ),
        const SizedBox(height: 12),
        Text(incident.title, style: Type.title),
        const SizedBox(height: 8),
        SeverityLabel(incident.severity),
        if (incident.description != incident.title) ...[
          const SizedBox(height: 12),
          Text(incident.description, style: Type.body),
        ],
        const SizedBox(height: Space.section),
        Panel(
          child: DataSheet([
            ('Tipo', incident.kind.label),
            ('Reportado', shortDate(incident.createdAt)),
            if (incident.severity.blocksVehicle && !incident.status.isFinal)
              (
                'Vehículo',
                'Fuera de servicio hasta que se cierre el incidente',
              ),
          ]),
        ),
        if (evidences.isNotEmpty || waitingFiles > 0)
          Section(
            title: 'Fotos y videos',
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (waitingFiles > 0)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: WaitingNote(
                      waitingFiles == 1
                          ? 'Falta subir 1 archivo.'
                          : 'Faltan subir $waitingFiles archivos.',
                    ),
                  ),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final evidence in evidences)
                      _EvidenceTile(key: ValueKey(evidence.id), evidence),
                  ],
                ),
              ],
            ),
          ),
        if (_diagnoses.isNotEmpty || newDiagnoses.isNotEmpty)
          Section(
            title: 'Diagnóstico',
            child: Panel(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  for (final (index, item) in [
                    for (final diagnosis in _diagnoses)
                      _diagnosis(
                        diagnosis.text,
                        shortDate(diagnosis.createdAt),
                      ),
                    for (final text in newDiagnoses)
                      _diagnosis(text, 'Por enviar', waiting: true),
                  ].indexed) ...[
                    if (index > 0) const Divider(height: 25, color: Nexus.line),
                    item,
                  ],
                ],
              ),
            ),
          ),
      ],
    );
  }

  Widget _diagnosis(String text, String when, {bool waiting = false}) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(text, style: Type.body),
      const SizedBox(height: 2),
      if (waiting) WaitingNote(when) else Text(when, style: Type.muted),
    ],
  );

  Widget _actions(Incident incident) {
    final next = incident.status.next;
    final diagnose = OutlinedButton.icon(
      onPressed: () => _writeDiagnosis(incident),
      icon: const Icon(LucideIcons.stethoscope),
      label: const Text('Agregar diagnóstico'),
    );
    if (next == null) return ActionBar(child: diagnose);
    final (label, action) = next == IncidentStatus.inReview
        ? ('Desliza para revisar', 'Empezar la revisión')
        : ('Desliza para resolver', 'Marcar como resuelto');
    return ActionBar(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          diagnose,
          const SizedBox(height: 10),
          SlideAction(
            key: ValueKey(next),
            label: label,
            action: action,
            onConfirmed: () => unawaited(_store.advance(incident, next)),
          ),
        ],
      ),
    );
  }

  Future<void> _writeDiagnosis(Incident incident) async {
    final text = await showModalBottomSheet<String>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const _DiagnosisSheet(),
    );
    if (text != null) await _store.diagnose(incident, text);
  }
}

class _DiagnosisSheet extends StatefulWidget {
  const _DiagnosisSheet();

  @override
  State<_DiagnosisSheet> createState() => _DiagnosisSheetState();
}

class _DiagnosisSheetState extends State<_DiagnosisSheet> {
  final _text = TextEditingController();

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => SheetBody(
    title: 'Agregar diagnóstico',
    text: 'Lo ven todas las empresas del incidente. No se puede editar.',
    children: [
      TextField(
        controller: _text,
        autofocus: true,
        minLines: 3,
        maxLines: 6,
        maxLength: 2000,
        textCapitalization: TextCapitalization.sentences,
        decoration: const InputDecoration(
          hintText: 'Qué encontraste y qué hace falta',
          counterText: '',
        ),
      ),
      const SizedBox(height: 16),
      ListenableBuilder(
        listenable: _text,
        builder: (context, _) => FilledButton(
          onPressed: _text.text.trim().isEmpty
              ? null
              : () => Navigator.pop(context, _text.text.trim()),
          child: const Text('Guardar diagnóstico'),
        ),
      ),
    ],
  );
}

class _EvidenceTile extends StatelessWidget {
  const _EvidenceTile(this.evidence, {super.key});

  final Evidence evidence;

  @override
  Widget build(BuildContext context) => Semantics(
    button: true,
    label: evidence.isVideo ? 'Ver video' : 'Ver foto',
    child: InkWell(
      onTap: () => unawaited(_open(context)),
      child: MediaFrame(
        child: evidence.isVideo ? const VideoIcon() : _image(BoxFit.cover),
      ),
    ),
  );

  Widget _image(BoxFit fit) => Image.network(
    evidence.url.toString(),
    fit: fit,
    errorBuilder: (_, _, _) =>
        const Icon(LucideIcons.imageOff, color: Nexus.muted),
  );

  Future<void> _open(BuildContext context) => showDialog<void>(
    context: context,
    useSafeArea: false,
    barrierColor: Colors.black,
    builder: (dialog) => Material(
      color: Colors.black,
      child: Stack(
        children: [
          Positioned.fill(
            child: evidence.isVideo
                ? VideoView(evidence.url)
                : InteractiveViewer(maxScale: 6, child: _image(BoxFit.contain)),
          ),
          SafeArea(
            child: Material(
              type: MaterialType.transparency,
              child: IconButton(
                tooltip: 'Cerrar',
                padding: const EdgeInsets.all(16),
                onPressed: () => Navigator.pop(dialog),
                icon: const Icon(LucideIcons.x),
              ),
            ),
          ),
        ],
      ),
    ),
  );
}

/// Marco de una foto o video, el mismo en el reporte y en el detalle.
class MediaFrame extends StatelessWidget {
  const MediaFrame({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => ClipRRect(
    borderRadius: BorderRadius.circular(8),
    child: Container(
      width: 108,
      height: 108,
      color: Nexus.raised,
      child: child,
    ),
  );
}

class VideoIcon extends StatelessWidget {
  const VideoIcon({super.key});

  @override
  Widget build(BuildContext context) => const Column(
    mainAxisAlignment: MainAxisAlignment.center,
    children: [
      Icon(LucideIcons.circlePlay, size: 30),
      SizedBox(height: 2),
      Text('Video', style: Type.small),
    ],
  );
}
