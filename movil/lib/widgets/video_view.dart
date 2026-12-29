import 'dart:async';

import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';
import 'package:video_player/video_player.dart';

import '../core/theme.dart';

/// Video de una evidencia. Un toque lo pausa o lo reanuda.
class VideoView extends StatefulWidget {
  const VideoView(this.url, {super.key});

  final Uri url;

  @override
  State<VideoView> createState() => _VideoViewState();
}

class _VideoViewState extends State<VideoView> {
  late final _video = VideoPlayerController.networkUrl(widget.url);

  @override
  void initState() {
    super.initState();
    unawaited(_open());
  }

  Future<void> _open() async {
    try {
      await _video.initialize();
      if (mounted) await _video.play();
    } on Exception {
      // El reproductor ya informa el error, o el navegador pide un toque antes
      // de reproducir con sonido. En ambos casos la pantalla lo muestra.
    }
  }

  @override
  void dispose() {
    unawaited(_video.dispose());
    super.dispose();
  }

  void _toggle(VideoPlayerValue value) =>
      unawaited(value.isPlaying ? _video.pause() : _video.play());

  @override
  Widget build(BuildContext context) => ValueListenableBuilder(
    valueListenable: _video,
    builder: (context, value, _) {
      if (value.hasError) {
        return const Center(
          child: Text(
            'Este teléfono no puede reproducir el video.',
            style: Type.body,
          ),
        );
      }
      if (!value.isInitialized) {
        return const Center(child: CircularProgressIndicator());
      }
      return Semantics(
        button: true,
        label: value.isPlaying ? 'Pausar' : 'Reproducir',
        child: GestureDetector(
          behavior: HitTestBehavior.opaque,
          onTap: () => _toggle(value),
          child: Stack(
            alignment: Alignment.center,
            children: [
              AspectRatio(
                aspectRatio: value.aspectRatio,
                // Sin esto, el video se queda con los toques en el navegador.
                child: IgnorePointer(child: VideoPlayer(_video)),
              ),
              if (!value.isPlaying)
                const Icon(LucideIcons.circlePlay, size: 64),
              Positioned(
                left: 20,
                right: 20,
                bottom: 28,
                child: VideoProgressIndicator(
                  _video,
                  allowScrubbing: true,
                  padding: const EdgeInsets.symmetric(vertical: 10),
                  colors: const VideoProgressColors(
                    playedColor: Nexus.accent,
                    bufferedColor: Nexus.muted,
                    backgroundColor: Nexus.line,
                  ),
                ),
              ),
            ],
          ),
        ),
      );
    },
  );
}
