import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  {
    type: "steps",
    items: [
      { title: "Trocar o plano de um usuário", text: "Em Usuários, escolha o plano na linha da pessoa. Vale na hora.", href: "/admin/usuarios" },
      { title: "Desativar um acesso", text: "Use **Desativar**: a pessoa sai na próxima ação. Você não pode desativar a si mesmo.", href: "/admin/usuarios" },
      { title: "Ajustar limites", text: "Em Planos e cotas, edite o plano. Campo vazio = **sem limite**. Vale para todos os usuários do plano na hora.", href: "/admin/planos" },
    ],
  },
  {
    type: "faq",
    items: [
      { q: "Planos iniciais", a: "Free (novos cadastros), Pro e Personal (sem limites, o do administrador)." },
      { q: "Onde ficam as alterações?", a: "Toda alteração de usuário, plano ou IA fica registrada na auditoria (nunca com senha ou chave)." },
      { q: "Como criar outro administrador?", a: "Marque **Administrador** na linha da pessoa, ou rode `python -m src.cli create-admin` no backend." },
    ],
  },
];

export default blocks;
