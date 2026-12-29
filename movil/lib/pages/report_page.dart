import 'dart:convert';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';
import 'package:image_picker/image_picker.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';

import '../core/incidents.dart';
import '../core/models.dart';
import '../core/theme.dart';
import '../data/incidents_store.dart';
import '../widgets/choice.dart';
import '../widgets/form_shell.dart';
import 'incident_page.dart';

/// Reporte de un incidente desde la orden del vehículo.
class ReportPage extends StatefulWidget {
  const ReportPage({super.key, required this.store, required this.order});

  final IncidentsStore store;
  final Order order;

  @override
  State<ReportPage> createState() => _ReportPageState();
}

class _ReportPageState extends State<ReportPage> {
  static const _maxFiles = 6;

  final _picker = ImagePicker();
  final _title = TextEditingController();
  final _details = TextEditingController();
  final _filesField = GlobalKey();
  final _files = <(MediaFile, Uint8List)>[];
  IncidentKind? _kind;
  Severity? _severity;
  bool _reading = false;
  bool _saving = false;
  final _kindField = GlobalKey();
  final _severityField = GlobalKey();
  bool _tried = false;

  /// Problemas con los archivos o al guardar.
  String? _error;

  @override
  void dispose() {
    _title.dispose();
    _details.dispose();
    super.dispose();
  }

  Future<void> _pick(Future<List<XFile>> Function() choose) async {
    setState(() => _error = null);
    try {
      final chosen = await choose();
      if (chosen.isEmpty || !mounted) return;
      setState(() => _reading = true);
      for (final file in chosen) {
        final problem = await _addFile(file);
        if (problem != null) _error = problem;
      }
    } on Exception {
      _error = 'No se pudo abrir el archivo. Intenta con otro.';
    } finally {
      if (mounted) {
        setState(() => _reading = false);
        WidgetsBinding.instance.addPostFrameCallback((_) => _showFiles());
      }
    }
  }

  /// Las miniaturas quedan al final del formulario.
  void _showFiles() {
    if (_files.isNotEmpty) revealField(_filesField);
  }

  /// Devuelve por qué no se agregó, o nulo si todo salió bien.
  Future<String?> _addFile(XFile file) async {
    if (_files.length >= _maxFiles) {
      return 'Se admiten hasta $_maxFiles archivos.';
    }
    if (await file.length() > MediaFile.maxBytes) {
      return 'Ese archivo supera los 50 MB. Graba un video más corto.';
    }
    final bytes = await file.readAsBytes();
    final type = mediaType(bytes);
    if (type == null) return 'Ese tipo de archivo no se admite.';
    final hash = await _sha256(bytes);
    if (_files.any((other) => other.$1.sha256 == hash)) return null;
    final name = file.name.isEmpty ? 'evidencia' : file.name;
    _files.add((
      MediaFile(
        id: IncidentsStore.newId(),
        name: name.length > 160 ? name.substring(name.length - 160) : name,
        contentType: type,
        size: bytes.length,
        sha256: hash,
      ),
      bytes,
    ));
    return null;
  }

  /// Por partes, para que la pantalla no se congele con un video.
  static Future<String> _sha256(Uint8List bytes) async {
    Digest? digest;
    final input = sha256.startChunkedConversion(
      ChunkedConversionSink.withCallback((values) => digest = values.single),
    );
    const step = 1 << 20;
    for (var start = 0; start < bytes.length; start += step) {
      final end = start + step < bytes.length ? start + step : bytes.length;
      input.add(Uint8List.sublistView(bytes, start, end));
      await Future<void>.delayed(Duration.zero);
    }
    input.close();
    return digest!.toString();
  }

  Future<void> _submit() async {
    final title = _title.text.trim();
    if (_kind == null || _severity == null || title.length < 3) {
      setState(() => _tried = true);
      if (_kind == null) {
        revealField(_kindField);
      } else if (_severity == null) {
        revealField(_severityField);
      }
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    final details = _details.text.trim();
    try {
      // Vuelve apenas queda guardado; el envío sigue por su cuenta.
      await widget.store.report(
        order: widget.order,
        kind: _kind!,
        severity: _severity!,
        title: title,
        description: details.isEmpty ? title : details,
        files: _files,
      );
      if (mounted) Navigator.pop(context, true);
    } on Exception {
      if (!mounted) return;
      setState(() {
        _saving = false;
        _error =
            'No hay espacio en el teléfono para guardar los archivos. '
            'Quita alguno e intenta de nuevo.';
      });
    }
  }

  @override
  Widget build(BuildContext context) => FormShell(
    title: 'Reportar incidente',
    plate: widget.order.plate,
    error: _error,
    action: _saving ? 'Guardando…' : 'Enviar reporte',
    onAction: _reading || _saving ? null : _submit,
    children: _form(),
  );

  List<Widget> _form() => [
    Field(
      key: _kindField,
      label: 'Tipo',
      error: _tried && _kind == null ? 'Elige qué tipo de incidente es.' : null,
      child: Choices(
        children: [
          for (final kind in IncidentKind.values)
            Choice(
              label: kind.label,
              selected: _kind == kind,
              onTap: () => setState(() => _kind = kind),
            ),
        ],
      ),
    ),
    Field(
      key: _severityField,
      label: 'Gravedad',
      error: _tried && _severity == null ? 'Elige la gravedad.' : null,
      help: _severity?.blocksVehicle ?? false
          ? 'El vehículo quedará fuera de servicio hasta que se cierre.'
          : null,
      child: Choices(
        children: [
          for (final severity in Severity.values)
            Choice(
              label: severity.label,
              selected: _severity == severity,
              onTap: () => setState(() => _severity = severity),
            ),
        ],
      ),
    ),
    Field(
      label: 'Qué pasó',
      error: _tried && _title.text.trim().length < 3
          ? 'Escribe en pocas palabras qué pasó.'
          : null,
      child: TextField(
        controller: _title,
        maxLength: 120,
        onChanged: (_) => setState(() {}),
        textCapitalization: TextCapitalization.sentences,
        decoration: const InputDecoration(
          hintText: 'Fuga de aceite',
          counterText: '',
        ),
      ),
    ),
    Field(
      label: 'Detalles (opcional)',
      child: TextField(
        controller: _details,
        minLines: 3,
        maxLines: 6,
        maxLength: 2000,
        textCapitalization: TextCapitalization.sentences,
        decoration: const InputDecoration(counterText: ''),
      ),
    ),
    Field(
      key: _filesField,
      label: 'Fotos y videos',
      help: 'Hasta $_maxFiles archivos. Videos de hasta 1 minuto y 50 MB.',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              _source(
                LucideIcons.camera,
                'Foto',
                () async => [
                  ?await _picker.pickImage(
                    source: ImageSource.camera,
                    maxWidth: 1920,
                    maxHeight: 1920,
                    imageQuality: 85,
                  ),
                ],
              ),
              const SizedBox(width: 8),
              _source(
                LucideIcons.video,
                'Video',
                () async => [
                  ?await _picker.pickVideo(
                    source: ImageSource.camera,
                    maxDuration: const Duration(seconds: 60),
                  ),
                ],
              ),
              const SizedBox(width: 8),
              _source(
                LucideIcons.images,
                'Galería',
                () => _picker.pickMultipleMedia(
                  maxWidth: 1920,
                  maxHeight: 1920,
                  imageQuality: 85,
                ),
              ),
            ],
          ),
          if (_reading)
            const Padding(
              padding: EdgeInsets.only(top: 12),
              child: LinearProgressIndicator(),
            ),
          if (_files.isNotEmpty) const SizedBox(height: 12),
          Choices(
            children: [
              for (final item in _files)
                _Preview(
                  file: item.$1,
                  bytes: item.$2,
                  onRemove: () => setState(() => _files.remove(item)),
                ),
            ],
          ),
        ],
      ),
    ),
  ];

  Widget _source(
    IconData icon,
    String label,
    Future<List<XFile>> Function() choose,
  ) => Expanded(
    child: OutlinedButton(
      onPressed: _reading || _saving ? null : () => _pick(choose),
      style: OutlinedButton.styleFrom(
        minimumSize: const Size.fromHeight(68),
        padding: EdgeInsets.zero,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon),
          const SizedBox(height: 4),
          Text(label, style: Type.small),
        ],
      ),
    ),
  );
}

class _Preview extends StatelessWidget {
  const _Preview({
    required this.file,
    required this.bytes,
    required this.onRemove,
  });

  final MediaFile file;
  final Uint8List bytes;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context) => Stack(
    children: [
      MediaFrame(
        child: file.isVideo
            ? const VideoIcon()
            : Image.memory(
                bytes,
                fit: BoxFit.cover,
                cacheWidth: 324,
                errorBuilder: (_, _, _) => const Icon(LucideIcons.image),
              ),
      ),
      Positioned(
        right: 0,
        top: 0,
        child: IconButton(
          tooltip: 'Quitar',
          onPressed: onRemove,
          style: IconButton.styleFrom(backgroundColor: Colors.black54),
          icon: const Icon(LucideIcons.x, size: 20),
        ),
      ),
    ],
  );
}
