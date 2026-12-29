import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../core/models.dart';
import '../data/orders_store.dart';
import '../widgets/choice.dart';
import '../widgets/form_shell.dart';
import '../widgets/signature_pad.dart';

/// Entrega del vehículo: quien lo recibe escribe su nombre y firma.
class DeliveryPage extends StatefulWidget {
  const DeliveryPage({super.key, required this.store, required this.order});

  final OrdersStore store;
  final Order order;

  @override
  State<DeliveryPage> createState() => _DeliveryPageState();
}

class _DeliveryPageState extends State<DeliveryPage> {
  final _name = TextEditingController();
  final _signature = SignatureController();
  SignerType _type = SignerType.employee;
  bool _saving = false;
  bool _tried = false;

  @override
  void dispose() {
    _name.dispose();
    _signature.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final name = _name.text.trim();
    if (name.length < 2 || _signature.isEmpty) {
      setState(() => _tried = true);
      return;
    }
    setState(() => _saving = true);
    final image = await _signature.toPng();
    unawaited(
      widget.store.deliver(
        widget.order,
        signerName: name,
        signerType: _type,
        signature: image,
      ),
    );
    if (mounted) Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) => FormShell(
    title: 'Entregar vehículo',
    plate: widget.order.plate,
    action: 'Entregar vehículo',
    onAction: _saving ? null : _save,
    children: [
      Field(
        label: 'Quién recibe el vehículo',
        error: _tried && _name.text.trim().length < 2
            ? 'Escribe el nombre de quien recibe.'
            : null,
        child: TextField(
          controller: _name,
          maxLength: 120,
          autocorrect: false,
          onChanged: (_) => setState(() {}),
          textCapitalization: TextCapitalization.words,
          textInputAction: TextInputAction.done,
          decoration: const InputDecoration(
            hintText: 'Nombre y apellido',
            counterText: '',
          ),
        ),
      ),
      Field(
        label: 'Es',
        child: Choices(
          children: [
            for (final type in SignerType.values)
              Choice(
                label: type.label,
                selected: type == _type,
                onTap: () => setState(() => _type = type),
              ),
          ],
        ),
      ),
      ListenableBuilder(
        listenable: _signature,
        builder: (context, _) => Field(
          label: 'Firma',
          help: 'Firma con el dedo dentro del recuadro.',
          error: _tried && _signature.isEmpty ? 'Falta la firma.' : null,
          action: TextButton(
            onPressed: _signature.isEmpty ? null : _signature.clear,
            child: const Text('Borrar firma'),
          ),
          child: SignaturePad(controller: _signature),
        ),
      ),
    ],
  );
}
