import {
  createElement,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";

type Recognition = {
  lang: string;
  continuous?: boolean;
  interimResults?: boolean;
  start(): void;
  stop(): void;
  abort(): void;
  onspeechstart: () => void;
  onspeechend: () => void;
  onresult: (event: {
    results: ArrayLike<
      ArrayLike<{ transcript: string }> & { isFinal?: boolean }
    >;
  }) => void;
  onerror: (event: { error: string }) => void;
  onend: () => void;
};
type Engine = new () => Recognition;
const browser = window as Window & {
  SpeechRecognition?: Engine;
  webkitSpeechRecognition?: Engine;
};
const Recognizer = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;
const synth = window.speechSynthesis;

export function useVoice(edit: (draft: string) => void) {
  const mic = useRef<Recognition | null>(null);
  const audio = useRef<SpeechSynthesisUtterance | null>(null);
  const [status, setStatus] = useState<ReactNode>("");
  const timer = useRef<number | undefined>(undefined);
  const original = useRef("");
  const [reading, setReading] = useState(-1);
  const [auto, setAuto] = useState(false);
  const supported = !!synth && !!window.SpeechSynthesisUtterance;

  function stop() {
    if (audio.current) {
      audio.current = null;
      synth.cancel();
    }
    setReading(-1);
  }
  function cancel(message = "") {
    const session = mic.current;
    mic.current = null;
    window.clearTimeout(timer.current);
    session?.abort();
    setStatus(message);
  }
  useEffect(
    () => () => {
      cancel();
      stop();
    },
    [],
  );

  function listen(draft: string) {
    if (!Recognizer) return;
    if (mic.current) {
      edit(original.current);
      return cancel("Dictation cancelled.");
    }
    stop();
    try {
      const session = new Recognizer();
      mic.current = session;
      original.current = draft;
      session.lang = "en-IN";
      session.continuous = true;
      session.interimResults = true;
      let stopping = false;
      let words = "";
      let silence = false;
      function finish() {
        if (mic.current !== session) return;
        window.clearTimeout(timer.current);
        mic.current = null;
        setStatus(
          words
            ? "Review your text before sending."
            : silence
              ? "Recording stopped after silence. Try again."
              : "No speech heard. Try again.",
        );
      }
      function finalize() {
        if (mic.current !== session || stopping) return;
        stopping = true;
        window.clearTimeout(timer.current);
        setStatus("Finishing recording…");
        // stop() flushes pending words. Keep accepting results until onend.
        timer.current = window.setTimeout(() => {
          finish();
          session.abort();
        }, 4000);
        try {
          session.stop();
        } catch {
          finish();
          session.abort();
        }
      }
      function listening(label: string, idle: boolean) {
        if (mic.current !== session || stopping) return;
        window.clearTimeout(timer.current);
        if (idle)
          timer.current = window.setTimeout(() => {
            silence = true;
            finalize();
          }, 10000);
        setStatus(
          createElement(
            "span",
            null,
            label,
            " ",
            createElement(
              "button",
              { type: "button", onClick: finalize },
              "Stop Recording",
            ),
          ),
        );
      }
      session.onspeechstart = () => listening("Listening…", false);
      session.onspeechend = () => {
        listening("Processing speech…", true);
      };
      session.onresult = (event) => {
        if (mic.current !== session) return;
        // The browser supplies the full session list: stable final segments
        // followed by a replaceable interim tail. Never append a replay twice.
        const segments = Array.from(event.results);
        const transcript = segments
          .map((r) => r[0]?.transcript.trim())
          .filter(Boolean)
          .join(" ");
        const next = transcript
          ? [draft.trimEnd(), transcript].filter(Boolean).join(" ")
          : draft;
        if (next.length > 500) {
          edit(draft);
          return cancel("Too long. Dictate a shorter request.");
        }
        words = transcript;
        edit(next);
        listening("Listening…", segments.at(-1)?.isFinal !== false);
      };
      session.onerror = ({ error }) => {
        if (mic.current !== session) return;
        const messages: Record<string, string> = {
          "no-speech": "No speech detected. Speak closer to the microphone.",
          network:
            "Speech network error. Check your connection or type instead.",
          "audio-capture": "Microphone unavailable. Check your input device.",
        };
        cancel(
          ["not-allowed", "service-not-allowed"].includes(error)
            ? "Microphone permission denied. Type or allow access."
            : messages[error] ||
                "Speech recognition failed. Type or try again.",
        );
      };
      session.onend = finish;
      listening("Listening…", true);
      session.start();
    } catch {
      cancel("Could not start the microphone. Type instead.");
    }
  }

  function speak(message: string, index: number) {
    stop();
    if (!supported || index === reading || mic.current) return;
    // Only server-authored chat replies. Never pass a profile, transcript,
    // order snapshot, restaurant data or a tool response to the speech API.
    if (
      /@|https?:|bearer|token|password|secret|api.key|[\w-]{30,}/i.test(message)
    ) {
      setStatus("This reply is available as text only.");
      return;
    }
    const utterance = new SpeechSynthesisUtterance(message);
    utterance.lang = "en-IN";
    audio.current = utterance;
    setReading(index);
    utterance.onend = () => {
      if (audio.current === utterance) stop();
    };
    utterance.onerror = () => {
      if (audio.current === utterance) {
        stop();
        setStatus("Playback unavailable. Read the reply above.");
      }
    };
    synth.speak(utterance);
  }
  return {
    listen,
    cancel,
    listening: !!mic.current,
    status,
    stop,
    reading,
    auto,
    setAuto,
    speak,
    supported,
    canListen: !!Recognizer,
  };
}
