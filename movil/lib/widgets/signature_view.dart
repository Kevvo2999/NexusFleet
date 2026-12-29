import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';
import '../data/orders_store.dart';

/// Firma de una orden entregada.
class SignatureView extends StatefulWidget {
  const SignatureView({super.key, required this.store, required this.orderId});

  final OrdersStore store;
  final String orderId;

  @override
  State<SignatureView> createState() => _SignatureViewState();
}

class _SignatureViewState extends State<SignatureView> {
  late Future<Uint8List> _image = widget.store.signature(widget.orderId);

  void _retry() =>
      setState(() => _image = widget.store.signature(widget.orderId));

  @override
  Widget build(BuildContext context) => FutureBuilder(
    future: _image,
    builder: (context, result) {
      if (result.hasError) {
        return Row(
          children: [
            const Expanded(
              child: Text('No se pudo cargar la firma.', style: Type.muted),
            ),
            TextButton(onPressed: _retry, child: const Text('Reintentar')),
          ],
        );
      }
      return Container(
        height: 130,
        padding: const EdgeInsets.all(8),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(8),
        ),
        child: result.hasData
            ? Image.memory(result.data!, semanticLabel: 'Firma de la entrega')
            : null,
      );
    },
  );
}
