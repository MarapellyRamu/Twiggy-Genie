import { useEffect, useRef, useState } from "react";

type Recognition = {
  lang: string;
  start(): void;
  abort(): void;
  onspeechend: () => void;
  onresult: (event: {
    results: ArrayLike<ArrayLike<{ transcript: string }>>;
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
  const [status, setStatus] = useState("");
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
    if (mic.current) return cancel("Dictation cancelled.");
    stop();
    try {
      const session = new Recognizer();
      mic.current = session;
      session.lang = "en-IN";
      session.onspeechend = () => {
        if (mic.current === session) setStatus("Processing speech…");
      };
      session.onresult = (event) => {
        if (mic.current !== session) return;
        const words = event.results[0]?.[0]?.transcript?.trim();
        if (!words) return cancel("No speech heard. Try again.");
        const next = [draft.trim(), words].filter(Boolean).join(" ");
        if (next.length > 500)
          return cancel("Too long. Dictate a shorter request.");
        edit(next);
        cancel("Review your text before sending.");
      };
      session.onerror = ({ error }) => {
        if (mic.current === session)
          cancel(
            ["not-allowed", "service-not-allowed"].includes(error)
              ? "Microphone permission denied. Type or allow access."
              : "Speech recognition failed. Type or try again.",
          );
      };
      session.onend = () => {
        if (mic.current === session) cancel("No speech heard. Try again.");
      };
      setStatus("Listening…");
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
