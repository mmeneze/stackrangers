const agentsPath = 'claude/agents'
const buildPath = 'claude/skills/build/SKILL.md'

export const agents = [
  [null, ['Implementation', 'Implementação'],
    'The main session turns the request into a spec with acceptance criteria, implements the feature, and fixes issues until the checks pass or a gate requires human action.',
    'A sessão principal transforma o pedido em uma especificação com critérios de aceite, implementa a funcionalidade e corrige os problemas até passar nas verificações ou chegar a uma etapa que exige ação humana.'],
  ['architecture-reader', ['Codebase reading', 'Leitura do sistema'],
    'Reads any codebase, old or new, and finds the patterns in use, architecture errors, gaps and risks, with the file and line of each.',
    'Lê qualquer sistema, antigo ou novo, e aponta os padrões usados, os erros de arquitetura, as lacunas e os riscos, com o arquivo e a linha de cada um.'],
  ['architect-reviewer', ['Architecture', 'Arquitetura'],
    'Reviews the plan before substantial changes and the finished code after them. Checks the pattern, boundaries, cost, scale, failure modes and reversibility.',
    'Revisa o plano antes de mudanças relevantes e o código pronto depois delas. Avalia o padrão, os limites entre módulos, custo, escala, cenários de falha e reversibilidade.'],
  ['spec-keeper', ['Living spec', 'Spec viva'],
    'Compares the request, the code, the specs and the behavior docs, and reports what is missing or no longer true.',
    'Compara o pedido, o código, as specs e os documentos de comportamento, e aponta o que falta ou deixou de ser verdade.'],
  ['security-auditor', ['Security', 'Segurança'],
    'Audits changes to access control, secrets, user input, dependencies and network boundaries. Reports risks by severity and suggests mitigations.',
    'Audita mudanças em controle de acesso, segredos, entradas de usuários, dependências e interfaces de rede. Classifica os riscos por gravidade e sugere mitigações.'],
  ['code-reviewer', ['Code review', 'Revisão de código'],
    'Checks the diff for bugs, edge cases, error handling, maintainability and test coverage. Sends findings back to the main agent for fixes.',
    'Examina as alterações em busca de bugs, casos de borda e problemas de tratamento de erros, manutenção ou cobertura. Retorna os achados ao agente principal para correção.'],
  ['design-reviewer', ['Design review', 'Revisão de design'],
    'Checks interface changes for hierarchy, interaction states and accessibility. Uses a screenshot when possible to review the actual result.',
    'Confere a hierarquia visual, os estados de interação e a acessibilidade de mudanças na interface. Quando possível, usa uma captura para avaliar a tela renderizada.'],
  ['acceptance-tester', ['Acceptance tests', 'Testes de aceitação'],
    'Writes tests from the spec alone, without reading the implementation, covering mixed data, empty input, a single item and extremes. The feature has to make them pass.',
    'Escreve testes só a partir da spec, sem ler a implementação, cobrindo dados mistos, entrada vazia, item único e extremos. A feature precisa fazê-los passar.'],
  ['test-runner', ['Tests', 'Testes'],
    'Runs the relevant test suite after a change and reports failures with where they occurred. The main agent applies any fixes.',
    'Roda a suíte de testes pertinente após a mudança e informa as falhas e onde ocorreram. As correções ficam com o agente principal.'],
  ['eval-runner', ['AI evaluations', 'Avaliações de IA'],
    'Runs AI behavior evaluations for changes to prompts, models, RAG or agent loops. Compares with a baseline and reports regressions.',
    'Roda avaliações de comportamento quando mudam prompts, modelos, RAG ou fluxos de agentes. Compara os resultados com a linha de base e aponta regressões.'],
  ['repo-auditor', ['Repository standards', 'Padrões do repositório'],
    'Audits repository conventions using prioritized checks, clearly marking what is missing and what could not be verified.',
    'Audita as convenções do repositório com verificações por prioridade e sinaliza tanto o que falta quanto o que não pôde verificar.'],
].map(([agent, title, en, pt]) => ({
  id: agent ? 'ranger-' + agent : '/ranger:build',
  path: agent ? agentsPath + '/ranger-' + agent + '.md' : buildPath,
  title,
  description: { en, pt },
}))

export const skillGroups = [
  {
    title: ['Explore and plan', 'Descobrir e planejar'],
    skills: [
      ['spec-writing', 'Define the behavior change and verifiable acceptance criteria before implementation.', 'Define a mudança de comportamento e os critérios de aceite verificáveis antes da implementação.'],
      ['architecture-design', 'Choose the pattern for the situation, record it in an ADR and check its consequences.', 'Escolhe o padrão para cada situação, registra a decisão em um ADR e avalia suas consequências.'],
    ],
  },
  {
    title: ['Build and observe', 'Construir e observar'],
    skills: [
      ['design-excellence', 'Guide interface design, interaction states, responsiveness and accessibility.', 'Orienta o design de interfaces, estados de interação, responsividade e acessibilidade.'],
      ['observability', 'Make failures diagnosable with structured events, context and safe logging.', 'Torna falhas rastreáveis com eventos estruturados, contexto e registros sem dados sensíveis.'],
    ],
  },
  {
    title: ['Verify and release', 'Validar e entregar'],
    skills: [
      ['eval-harness', 'Version executable AI behavior evaluations and compare runs to a baseline.', 'Versiona avaliações executáveis de comportamento de IA e compara os resultados com uma linha de base.'],
      ['release-readiness', 'Cycle through release criteria, rerun checks after fixes and require human approval before deploying.', 'Percorre os critérios de entrega, repete as verificações após correções e exige aprovação humana antes da implantação.'],
    ],
  },
]

export const commands = [
  ['setup', 'Prepare StackRangers for the current project.', 'Prepara o StackRangers no projeto atual.'],
  ['idea', 'Turn an idea into a concise PRD, an architecture review and specs ready to build.', 'Transforma uma ideia em PRD e especificações prontas para implementar.'],
  ['architecture', 'Read any project, document its architecture and rules, and plan a safe re-architecture.', 'Lê qualquer projeto, documenta a arquitetura e as regras, e planeja uma rearquitetura segura.'],
  ['build', 'Implement a feature and verify its acceptance criteria.', 'Implementa uma funcionalidade e verifica os critérios de aceite.'],
  ['check', 'Review a finished change or pull request before merge, whoever wrote it.', 'Revisa uma alteração ou um pull request antes do merge, seja quem for o autor.'],
  ['instrument', 'Audit error handling and logging.', 'Audita o tratamento de erros e os registros.'],
  ['repo-setup', 'Audit or standardize a repository against verifiable P0/P1/P2 items.', 'Audita ou padroniza um repositório.'],
  ['daily-check', 'Diagnose repository health and triage work.', 'Faz a triagem e diagnostica a saúde do repositório.'],
  ['retro', 'Turn lessons from a build or incident into durable project instructions.', 'Registra aprendizados como instruções do projeto.'],
]
