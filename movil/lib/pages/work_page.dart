import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../core/models.dart';
import '../core/theme.dart';
import '../data/orders_store.dart';
import '../widgets/choice.dart';
import '../widgets/form_shell.dart';

/// Registro del trabajo: quién lo hizo, qué se hizo y cómo es el vehículo.
class WorkPage extends StatefulWidget {
  const WorkPage({super.key, required this.store, required this.order});

  final OrdersStore store;
  final Order order;

  @override
  State<WorkPage> createState() => _WorkPageState();
}

class _WorkPageState extends State<WorkPage> {
  static const _colors = [
    'Blanco', 'Negro', 'Plata', 'Gris', 'Rojo', 'Azul', //
  ];

  late final _work = widget.order.work;
  late final _service = TextEditingController(text: _work?.service);
  late final _color = TextEditingController(text: _work?.color);
  late Worker? _worker = switch (_work) {
    final work? => Worker(id: work.workerId, name: work.workerName),
    null => null,
  };
  late bool _babySeat = _work?.babySeat ?? false;
  final _workerField = GlobalKey();
  bool _tried = false;

  @override
  void initState() {
    super.initState();
    unawaited(widget.store.loadWorkers());
  }

  @override
  void dispose() {
    _service.dispose();
    _color.dispose();
    super.dispose();
  }

  void _save() {
    final service = _service.text.trim();
    final color = _color.text.trim();
    final worker = _worker;
    if (worker == null || service.isEmpty || color.isEmpty) {
      setState(() => _tried = true);
      if (worker == null) revealField(_workerField);
      return;
    }
    unawaited(
      widget.store.registerWork(
        widget.order,
        Work(
          workerId: worker.id,
          workerName: worker.name,
          service: service,
          color: color,
          babySeat: _babySeat,
        ),
      ),
    );
    Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) => FormShell(
    title: _work == null ? 'Registrar trabajo' : 'Editar trabajo',
    plate: widget.order.plate,
    action: 'Guardar trabajo',
    onAction: _save,
    children: [
      Field(
        key: _workerField,
        label: 'Quién lo hizo',
        error: _tried && _worker == null
            ? 'Elige quién hizo el trabajo.'
            : null,
        child: ListenableBuilder(
          listenable: widget.store,
          builder: (context, _) => _workers(),
        ),
      ),
      Field(
        label: 'Servicio',
        error: _tried && _service.text.trim().isEmpty
            ? 'Escribe qué servicio se hizo.'
            : null,
        child: TextField(
          controller: _service,
          maxLength: 500,
          minLines: 1,
          maxLines: 4,
          onChanged: (_) => setState(() {}),
          textCapitalization: TextCapitalization.sentences,
          decoration: const InputDecoration(
            hintText: 'Lavado completo y aspirado',
            counterText: '',
          ),
        ),
      ),
      Field(
        label: 'Color del vehículo',
        error: _tried && _color.text.trim().isEmpty
            ? 'Elige un color o escribe otro.'
            : null,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Choices(
              children: [
                for (final color in _colors)
                  Choice(
                    label: color,
                    selected: _color.text.trim() == color,
                    onTap: () => setState(() => _color.text = color),
                  ),
              ],
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _color,
              maxLength: 50,
              textCapitalization: TextCapitalization.sentences,
              onChanged: (_) => setState(() {}),
              decoration: const InputDecoration(
                hintText: 'Otro color',
                counterText: '',
              ),
            ),
          ],
        ),
      ),
      SwitchListTile(
        contentPadding: EdgeInsets.zero,
        value: _babySeat,
        activeTrackColor: Nexus.ok,
        onChanged: (value) => setState(() => _babySeat = value),
        title: const Text('Lleva silla para bebé', style: Type.strong),
      ),
    ],
  );

  Widget _workers() {
    final chosen = _worker;
    final workers = [
      ...widget.store.workers,
      // Quien ya figuraba puede haber dejado de estar activo.
      if (chosen != null && !widget.store.workers.any((w) => w.id == chosen.id))
        chosen,
    ];
    if (workers.isEmpty) {
      return Text(
        widget.store.online == false
            ? 'La lista de trabajadores se descarga cuando hay conexión.'
            : 'Un administrador o supervisor debe agregar primero a los '
                  'trabajadores en la web.',
        style: Type.muted,
      );
    }
    return Choices(
      children: [
        for (final worker in workers)
          Choice(
            label: worker.name,
            selected: worker.id == chosen?.id,
            onTap: () => setState(() => _worker = worker),
          ),
      ],
    );
  }
}
