import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';

import '../core/api.dart';
import '../core/theme.dart';
import '../widgets/form_shell.dart';
import '../widgets/highway.dart';

class LoginPage extends StatefulWidget {
  const LoginPage({super.key, required this.api});

  final Api api;

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  bool _hidden = true;
  bool _tried = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.api.expired) _error = 'Tu sesión terminó. Ingresa de nuevo.';
  }

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_busy) return;
    if (_email.text.trim().isEmpty || _password.text.isEmpty) {
      setState(() => _tried = true);
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.api.login(_email.text, _password.text);
    } on Exception catch (error) {
      if (mounted) setState(() => _error = error.toString());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: LayoutBuilder(
      builder: (context, box) => SingleChildScrollView(
        child: ConstrainedBox(
          constraints: BoxConstraints(minHeight: box.maxHeight),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // Con el teclado abierto cede su espacio al formulario.
              SizedBox(
                height: (box.maxHeight * .4).clamp(120, 360),
                child: const DecoratedBox(
                  position: DecorationPosition.foreground,
                  // La carretera se pierde en la oscuridad, sin un corte.
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      stops: [.45, 1],
                      colors: [Color(0x00101317), Nexus.bg],
                    ),
                  ),
                  child: Highway(),
                ),
              ),
              Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 440),
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(24, 0, 24, 32),
                    child: AutofillGroup(child: _form()),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    ),
  );

  Widget _form() => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      Row(
        children: [
          Image.asset(
            'assets/images/marca.png',
            width: 52,
            height: 52,
            excludeFromSemantics: true,
          ),
          const SizedBox(width: 14),
          const Expanded(child: Text('NEXUS FLEET', style: Type.title)),
        ],
      ),
      const SizedBox(height: 10),
      Text(
        'Ingresa con tu cuenta de empresa.',
        style: Type.body.copyWith(color: Nexus.muted),
      ),
      const SizedBox(height: Space.section),
      Field(
        label: 'Correo',
        gap: 16,
        error: _tried && _email.text.trim().isEmpty
            ? 'Escribe tu correo.'
            : null,
        child: TextField(
          controller: _email,
          enabled: !_busy,
          keyboardType: TextInputType.emailAddress,
          textInputAction: TextInputAction.next,
          autocorrect: false,
          autofillHints: const [AutofillHints.username],
        ),
      ),
      Field(
        label: 'Contraseña',
        gap: 0,
        error: _tried && _password.text.isEmpty
            ? 'Escribe tu contraseña.'
            : null,
        child: TextField(
          controller: _password,
          enabled: !_busy,
          obscureText: _hidden,
          textInputAction: TextInputAction.done,
          autofillHints: const [AutofillHints.password],
          onSubmitted: (_) => _submit(),
          decoration: InputDecoration(
            suffixIcon: IconButton(
              tooltip: _hidden ? 'Mostrar contraseña' : 'Ocultar contraseña',
              onPressed: () => setState(() => _hidden = !_hidden),
              icon: Icon(
                _hidden ? LucideIcons.eye : LucideIcons.eyeOff,
                color: Nexus.muted,
              ),
            ),
          ),
        ),
      ),
      if (_error != null) ...[const SizedBox(height: 14), FieldError(_error!)],
      const SizedBox(height: 24),
      FilledButton(
        onPressed: _busy ? null : _submit,
        child: Text(_busy ? 'Ingresando…' : 'Ingresar'),
      ),
    ],
  );
}
