import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'core/api.dart';
import 'core/theme.dart';
import 'data/media_store.dart';
import 'pages/home_page.dart';
import 'pages/login_page.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final prefs = await SharedPreferences.getInstance();
  runApp(NexusApp(api: Api(prefs), prefs: prefs, media: openMediaStore()));
}

class NexusApp extends StatefulWidget {
  const NexusApp({
    super.key,
    required this.api,
    required this.prefs,
    required this.media,
  });

  final Api api;
  final SharedPreferences prefs;
  final MediaStore media;

  @override
  State<NexusApp> createState() => _NexusAppState();
}

class _NexusAppState extends State<NexusApp> {
  final _navigator = GlobalKey<NavigatorState>();

  @override
  void initState() {
    super.initState();
    widget.api.addListener(_closePages);
  }

  @override
  void dispose() {
    widget.api.removeListener(_closePages);
    super.dispose();
  }

  /// Si la sesión termina con una orden abierta, se vuelve al ingreso.
  void _closePages() {
    if (widget.api.user == null) {
      _navigator.currentState?.popUntil((route) => route.isFirst);
    }
  }

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'Nexus Fleet',
    navigatorKey: _navigator,
    debugShowCheckedModeBanner: false,
    theme: nexusTheme(),
    // En una tableta o un PC la app conserva el ancho de lectura.
    builder: (context, child) => ColoredBox(
      color: Nexus.bar,
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 640),
          child: child,
        ),
      ),
    ),
    home: ListenableBuilder(
      listenable: widget.api,
      builder: (context, _) {
        final user = widget.api.user;
        return AnimatedSwitcher(
          duration: const Duration(milliseconds: 320),
          child: user == null
              ? LoginPage(api: widget.api)
              : HomePage(
                  key: ValueKey(user.id),
                  api: widget.api,
                  user: user,
                  prefs: widget.prefs,
                  media: widget.media,
                ),
        );
      },
    ),
  );
}
