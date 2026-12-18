"use client";

/** Tour de primeiro uso: 6 passos curtos, uma vez por navegador (localStorage). Dá para refazer em Ajuda. */
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { CalendarDays, HelpCircle, Images, Moon, Sparkles, Telescope } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Button, Modal } from "@/src/components/ui";

export const TOUR_KEY = "sc-tour-v1";
export const START_TOUR_EVENT = "sc-start-tour";

export function startTour() {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(START_TOUR_EVENT));
}

const STEPS: { icon: LucideIcon; title: string; text: string; href?: string; cta?: string }[] = [
  {
    icon: Sparkles,
    title: "Bem-vindo ao SmartCosmos",
    text: "Um caminho só, do planejamento à foto tratada: cadastre o equipamento, escolha a noite, fotografe, envie os arquivos e deixe o Auto-Cosmos tratar. Em 1 minuto mostramos onde fica cada coisa.",
  },
  {
    icon: Telescope,
    title: "1. Equipamentos e kits",
    text: "Comece aqui. Escolha a câmera e a lente ou telescópio no catálogo e monte um kit: ele define o tempo máximo de exposição e o campo de visão em todo o resto do app.",
    href: "/equipamentos",
    cta: "Abrir Equipamentos",
  },
  {
    icon: CalendarDays,
    title: "2. Calendário e planejador",
    text: "O calendário mostra Lua nova, chuvas de meteoros e eclipses (com lembrete no sino do topo). O planejador diz a melhor hora para cada alvo no seu local e gera a ficha de campo para imprimir.",
    href: "/planejador",
    cta: "Abrir o planejador",
  },
  {
    icon: Images,
    title: "3. Processar fotos",
    text: "Envie os RAW (e darks, flats e bias, se tiver). O SmartCosmos descarta os frames ruins, empilha, diz o que a imagem tem de problema e já sugere o tratamento: um clique aplica.",
    href: "/processar",
    cta: "Abrir Processar fotos",
  },
  {
    icon: Moon,
    title: "4. Modo vermelho",
    text: "No campo, aperte R (ou o botão da lua no topo): a tela toda fica vermelha e não atrapalha a sua visão noturna.",
  },
  {
    icon: HelpCircle,
    title: "5. Ajuda em qualquer tela",
    text: "F1 abre os guias da tela atual. Se não achar, escreva a dúvida com suas palavras e use “Perguntar ao manual”: a IA responde só com o que está nos guias.",
  },
];

export function FirstRunTour() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [i, setI] = useState(0);

  useEffect(() => {
    const start = () => {
      setI(0);
      setOpen(true);
    };
    if (!localStorage.getItem(TOUR_KEY)) start();
    window.addEventListener(START_TOUR_EVENT, start);
    return () => window.removeEventListener(START_TOUR_EVENT, start);
  }, []);

  const finish = () => {
    localStorage.setItem(TOUR_KEY, new Date().toISOString());
    setOpen(false);
  };
  const step = STEPS[i];
  const last = i === STEPS.length - 1;

  return (
    <Modal
      open={open}
      onClose={finish}
      title={step.title}
      footer={
        <>
          <span className="mr-auto self-center text-xs text-ink-faint">
            {i + 1} de {STEPS.length}
          </span>
          <Button variant="ghost" onClick={finish}>
            {last ? "Fechar" : "Pular o tour"}
          </Button>
          {step.href && (
            <Button
              variant="secondary"
              onClick={() => {
                finish();
                router.push(step.href!);
              }}
            >
              {step.cta}
            </Button>
          )}
          {last ? (
            <Button
              onClick={() => {
                finish();
                router.push("/equipamentos");
              }}
            >
              Começar pelos equipamentos
            </Button>
          ) : (
            <Button onClick={() => setI(i + 1)}>Próximo</Button>
          )}
        </>
      }
    >
      <div className="flex gap-4">
        <step.icon className="h-10 w-10 shrink-0 text-accent" aria-hidden />
        <p className="text-sm text-ink">{step.text}</p>
      </div>
      <div className="mt-4 flex justify-center gap-1.5" aria-hidden>
        {STEPS.map((_, k) => (
          <span key={k} className={k === i ? "h-1.5 w-5 rounded-full bg-accent" : "h-1.5 w-1.5 rounded-full bg-line"} />
        ))}
      </div>
    </Modal>
  );
}
