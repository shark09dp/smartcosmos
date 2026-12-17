# SmartCosmos

Astrofotografia para iniciantes: equipamentos e calculadoras de exposição, planejador de sessões, calendário astronômico, fichas de campo imprimíveis e (nas próximas fases) empilhamento e tratamento com um Copiloto de IA.

> Projeto em desenvolvimento, hoje para **uso pessoal**. Alguns componentes planejados têm licença de uso não comercial; veja [docs/DECISOES.md](docs/DECISOES.md).

## Rodar na sua máquina
Pré-requisito: Docker Desktop.

```powershell
copy .env.example .env      # preencha SECRET_KEY e FIELD_ENCRYPTION_KEYS (instruções no arquivo)
docker compose up -d --build   # ou dê dois cliques em iniciar.bat
docker compose exec backend python -m src.cli create-admin --email voce@exemplo.com --name "Seu Nome"
```

Endereços:
- app: http://localhost:3030
- API: http://localhost:8030/docs

Passo a passo completo e solução de problemas: [docs/AMBIENTE_LOCAL.md](docs/AMBIENTE_LOCAL.md).

## Documentação
- [CLAUDE.md](CLAUDE.md): regras do projeto, Definition of Done, esteira Git.
- [ARCHITECTURE.md](ARCHITECTURE.md): serviços, tabelas, autenticação, cotas, IA.
- [docs/CHANGELOG_TECNICO.md](docs/CHANGELOG_TECNICO.md): o que foi entregue em cada fase.
- [docs/BACKLOG.md](docs/BACKLOG.md): o que falta, incluindo o obrigatório antes de abrir o software para outras pessoas.

## Créditos de dados
Veja a página `/creditos` no app.
