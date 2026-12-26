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

type Phase =
  | "Idle"
  | "Listening"
  | "Processing speech"
  | "Thinking"
  | "Speaking"
  | "Awaiting confirmation"
  | "Error";
type Submit = (words: string, signal: AbortSignal) => Promise<string>;

// Classify a single utterance. The server independently decides tool permissions.
function eligible(words: string) {
  const text = words
    .toLowerCase()
    .replace(/[.!?]+$/, "")
    .trim();
  if (
    /^(?:preview(?: my order| order)?|checkout|check out|(?:track|show|where is)(?: my| the)?(?: existing)? order(?: status)?)$/.test(
      text,
    )
  )
    return true;
  if (
    /^(?:please )?add (?:the|an?|one|that|this|it|option|dish|item)$/.test(
      text,
    ) ||
    /\b(?:yes|yeah|ok|okay|confirm|approve|accept|buy|order|pay|cancel|place|delete|submit|send|put|haan|han|mat|password|token|address|secret|bearer|never|not|don't)\b|@/i.test(
      text,
    )
  )
    return false;
  return (
    /^(?:please )?(?:add (?:the )?(?:first|second|third|fourth|fifth|sixth|1st|2nd|3rd|4th|5th|6th)(?: option| one| dish| item)?(?: to (?:my |the )?cart)?|add (?:the )?[a-z][\w ()-]+|i want (?:that|this|the) combo|make (?:it|that) (?:one|two|three|four|five|ten|\d+)|remove (?:that item|it|this item|the [a-z ]+)(?: from (?:my |the )?cart)?|(?:swap|replace) (?:that|it|this|that item|the dish) (?:with |for )?(?:something |a )?(?:less spicy|milder)(?: option| dish)?|open (?:the )?menu(?: .+)?|isko (?:ek|do|teen) kar do)$/.test(
      text,
    ) ||
    /^(?:cart dikhao|(?:breakfast|lunch|evening snack|dinner) ideas)$/.test(
      text,
    ) ||
    /^(?:please )?(?:find|show|recommend|suggest|search|list|view|what(?:'s| is)|mujhe)\s+(?!me$|for$|the$).{2,}$/.test(
      text,
    )
  );
}

export function useVoice(edit: (draft: string) => void, submit: Submit) {
  const send = useRef(submit);
  send.current = submit;
  const conversation = useRef<AbortController | null>(null);
  const paused = useRef(false);
  const [phase, setPhase] = useState<Phase>("Idle");
  const [pause, setPause] = useState(1500);
  const watchdog = useRef<number | undefined>(undefined);
  const playbackTimer = useRef<number | undefined>(undefined);
  const mic = useRef<Recognition | null>(null);
  const audio = useRef<SpeechSynthesisUtterance | null>(null);
  const [status, setStatus] = useState<ReactNode>("");
  const timer = useRef<number | undefined>(undefined);
  const original = useRef("");
  const [reading, setReading] = useState(-1);
  const [auto, setAuto] = useState(false);
  const supported = !!synth && !!window.SpeechSynthesisUtterance;

  function stop() {
    window.clearTimeout(playbackTimer.current);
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
    window.clearTimeout(watchdog.current);
    session?.abort();
    setStatus(message);
    setPhase(message && message !== "Dictation cancelled." ? "Error" : "Idle");
  }
  function end() {
    paused.current = false;
    conversation.current?.abort();
    conversation.current = null;
    cancel();
    stop();
  }
  function suspend() {
    if (!conversation.current) return;
    paused.current = true;
    cancel();
    stop();
    setPhase("Awaiting confirmation");
    setStatus("Review on screen. Tap Resume to continue listening.");
  }
  useEffect(() => {
    window.addEventListener("pagehide", end);
    return () => {
      window.removeEventListener("pagehide", end);
      end();
    };
  }, []);

  function begin() {
    if (!Recognizer || !supported || mic.current || conversation.current)
      return;
    conversation.current = new AbortController();
    listen("");
  }

  async function answer(text: string, run: AbortController) {
    setPhase("Thinking");
    setStatus("Checking with Genie…");
    try {
      const reply = await send.current(text, run.signal);
      if (run.signal.aborted || paused.current) return;
      if (!reply) return cancel("Voice paused. Check the chat or try again.");
      setPhase("Speaking");
      setStatus("Playing Genie's reply");
      speak(reply, -2, run);
    } catch {
      if (!run.signal.aborted)
        cancel("Unable to finish that request. Try again.");
    }
  }

  function listen(draft: string) {
    if (!Recognizer) return;
    if (mic.current) {
      edit(original.current);
      return cancel("Dictation cancelled.");
    }
    stop();
    const run = conversation.current;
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
      let finalOnly = false;
      let spokeAgain = false;
      function finish(flushed = true) {
        if (mic.current !== session) return;
        window.clearTimeout(timer.current);
        window.clearTimeout(watchdog.current);
        mic.current = null;
        if (run) {
          if (!flushed || !words || !finalOnly || spokeAgain)
            return cancel(
              words
                ? "Incomplete speech. Review or try again."
                : "No speech heard. Tap Resume to try again.",
            );
          if (!eligible(words)) {
            setPhase("Awaiting confirmation");
            setStatus(
              "Nothing sent. Edit and send a cart request, or use the on-screen approval controls.",
            );
            return;
          }
          void answer(words, run);
          return;
        }
        setPhase("Idle");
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
        setPhase("Processing speech");
        window.clearTimeout(timer.current);
        setStatus("Finishing recording…");
        // stop() flushes pending words. Keep accepting results until onend.
        timer.current = window.setTimeout(() => {
          finish(false);
          session.abort();
        }, 4000);
        try {
          session.stop();
        } catch {
          finish(false);
          session.abort();
        }
      }
      function listening(label: string, idle: boolean) {
        if (mic.current !== session || stopping) return;
        setPhase(
          label.startsWith("Listening") ? "Listening" : "Processing speech",
        );
        window.clearTimeout(timer.current);
        if (idle)
          timer.current = window.setTimeout(
            () => {
              silence = true;
              finalize();
            },
            run && words
              ? /^(?:please )?(?:find|show|recommend|suggest|search|view)(?: me| for| the)?[.!? ]*$/i.test(
                  words,
                )
                ? 6000
                : pause
              : 10000,
          );
        if (run) {
          setStatus(
            "Searches and cart edits send automatically. Tap the draft to edit.",
          );
          return;
        }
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
      session.onspeechstart = () => {
        spokeAgain = true;
        listening("Listening…", false);
      };
      session.onspeechend = () => {
        listening("Processing speech…", true);
      };
      session.onresult = (event) => {
        if (mic.current !== session) return;
        // The browser supplies the full session list: stable final segments
        // followed by a replaceable interim tail. Never append a replay twice.
        const segments = Array.from(event.results);
        finalOnly =
          segments.length > 0 && segments.every((r) => r.isFinal === true);
        spokeAgain = false;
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
        listening("Listening…", !!run || segments.at(-1)?.isFinal !== false);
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
      session.onend = () => finish();
      listening("Listening…", true);
      watchdog.current = window.setTimeout(() => {
        if (mic.current === session)
          cancel("Recording timed out. Review your draft.");
      }, 45000);
      session.start();
    } catch {
      cancel("Could not start the microphone. Type instead.");
    }
  }

  function speak(message: string, index: number, run?: AbortController) {
    stop();
    if (!supported || (!run && index === reading) || mic.current) return;
    // Only server-authored chat replies. Never pass a profile, transcript,
    // order snapshot, restaurant data or a tool response to the speech API.
    if (
      /@|https?:|bearer|token|password|secret|api.key|[\w-]{30,}/i.test(message)
    ) {
      cancel("This reply is available as text only.");
      return;
    }
    const utterance = new SpeechSynthesisUtterance(message);
    utterance.lang = "en-IN";
    audio.current = utterance;
    setReading(index);
    utterance.onend = () => {
      if (audio.current !== utterance) return;
      stop();
      if (run && !run.signal.aborted) {
        timer.current = window.setTimeout(() => {
          if (!run.signal.aborted) listen("");
        }, 350);
      }
    };
    utterance.onerror = () => {
      if (audio.current === utterance) {
        stop();
        cancel("Playback unavailable. Read the reply above.");
      }
    };
    playbackTimer.current = window.setTimeout(() => {
      if (audio.current === utterance) {
        stop();
        cancel("Playback timed out. Read the reply above.");
      }
    }, 30000);
    try {
      synth.speak(utterance);
    } catch {
      stop();
      cancel("Playback unavailable.");
    }
  }
  return {
    phase,
    pause,
    setPause,
    begin,
    end,
    suspend,
    review: (text: string) => {
      const run = conversation.current;
      if (!run || !["Error", "Awaiting confirmation"].includes(phase)) return;
      if (!eligible(text)) {
        setStatus(
          "Try a clear search or cart command. Approve orders only on screen.",
        );
        return;
      }
      paused.current = false;
      void answer(text, run);
    },
    active: !!conversation.current,
    resume: () => {
      if (
        conversation.current &&
        !mic.current &&
        !audio.current &&
        (phase === "Error" || phase === "Awaiting confirmation")
      ) {
        paused.current = false;
        edit("");
        listen("");
      }
    },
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
