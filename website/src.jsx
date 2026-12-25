import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { agents, commands, skillGroups } from './field-guide.js'
import { OPEN_SETTINGS_EVENT, clearAnalyticsCookies, currentRegion, readConsent, saveConsent, shouldActivate, shouldLoadAnalytics, startAnalytics } from './analytics.js'
import './styles.css'

const repo = 'https://github.com/mmeneze/stackrangers'
const art = import.meta.env.BASE_URL + 'engineering-team.webp'
const brand = import.meta.env.BASE_URL + 'brand-reference.webp'
const tour = import.meta.env.BASE_URL + 'stackrangers-tour.mp4'
const poster = import.meta.env.BASE_URL + 'tour-poster.webp'
const sourceRoot = repo + '/blob/main/'
const platforms = ['Claude Code', 'GitHub Copilot', 'Codex', 'Cursor', 'Kiro']
const targets = ['', 'copilot', 'codex', 'cursor', 'kiro']
const installerUrl = 'https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.py'

const translations = {
  en: {
    nav: ['Workflow', 'Install', 'Docs', 'Team', 'Skills'], hero: ['One command.', 'A team of reviewers.'],
    intro: 'StackRangers helps your coding agent plan, build, and verify a feature. Specialized reviewers check the work, and sensitive actions stay under human control.',
    cta: 'Get started', source: 'View on GitHub', imageAlt: 'Pixel-art cutaway of a grassy hill with an anthill entrance and eight robotic ants at work across two underground levels',
    team: 'Meet the team',
    teamIntro: 'One agent builds. Specialists check the work as needed. The gate-guard hook controls sensitive actions.',
    tour: 'Watch StackRangers in action',
    watch: 'Watch the video',
    tourIntro: 'A pixel-art tour of a CSV export feature, from the first idea to human approval.',
    download: 'Download the video',
    skills: 'Explore the skills',
    skillsIntro: 'Select a stage to see how the main agent works and open the original skill definitions.',
    skillStages: 'Methodology skills',
    commands: 'Commands',
    workflow: 'From request to release', demo: 'Interactive demo', step: 'Next step', reset: 'Start again',
    stages: ['Specify', 'Implement', 'Review', 'Verify'],
    request: 'add CSV export to the reports page',
    logs: [
      ['Write acceptance criteria', 'Export the active report filters as CSV. Preserve the selected date range.'],
      ['Implement the feature', 'The main agent adds the export path and writes tests for filters and empty results.'],
      ['Review and fix', 'A reviewer flags a date-range error. The main agent fixes it and reruns the checks.'],
      ['Stop at the release gate', 'Tests pass. Deployment waits for human authorization.'],
    ],
    strengths: [
      ['Independent review', 'Specialists cover architecture, the spec, security, code, design, tests, AI evaluations, and repository standards. They report findings without changing the code.'],
      ['Human control', 'A deterministic hook checks sensitive actions. Deployment and production changes require approval or are handed back to you, depending on the host.'],
      ['A record of the work', 'Acceptance criteria and progress live in the spec, so a new session can pick up where the previous one stopped.'],
    ],
    install: 'Install StackRangers', installation: 'Select your coding agent to get the install command.',
    requirements: 'Requires Git (Git for Windows on Windows) and Python 3.8 or later. Open a terminal at the root of the project where you want to use StackRangers.',
    shell: 'Terminal', claudeWhere: 'Where you type it',
    claudeModes: ['System terminal (PowerShell, Terminal)', 'Claude Code chat (already open)'],
    claudeSteps: [['In the terminal: add the marketplace', 'In the terminal: install the plugin', 'In the terminal: check the installation'],
      ['In the Claude Code chat: add the marketplace', 'In the Claude Code chat: install the plugin', 'In the Claude Code chat: check the installation']],
    claudeCheck: 'Expect ranger@stackrangers with Scope: user and Status: enabled. Scope: project means it only works in that one folder: install it again from here.',
    claudeHost: 'Plugins install in Claude Code (the claude CLI or its VS Code and JetBrains extensions). The claude.ai chat cannot run these commands.',
    adapterSteps: ['Download the installer', 'Install in this project'],
    claudeChat: 'Then start a NEW Claude Code session in your project folder (run claude there, or reopen Claude Code in that folder) and type these commands in the chat, in order.',
    copilotChat: 'Open the same project folder in VS Code. Start a new GitHub Copilot Chat session with the Copilot harness and enter this command in the chat.',
    otherChat: 'Open the agent in the same project and enter this command in the chat.',
    adapterCheck: 'The installer ends with the next steps for your agent. Commit the files it wrote and AGENTS.md so your whole team gets them.',
    copilotCheck: 'To check: Command Palette, Chat: Open Customizations, Skills. ranger-build must be listed.',
    pythonHint: 'If py is unavailable on Windows, use python in the second command. Do not use python3 there: it is usually the Microsoft Store shortcut.',
    update: 'Installed before? Update with claude plugin marketplace update stackrangers and then claude plugin update ranger@stackrangers.',
    troubleshooting: 'Skill missing from autocomplete? Check the installation guide.',
    example: 'add CSV export',
    copy: 'Copy command', copied: 'Copied', copyFailed: 'Select the command to copy it manually.',
    manual: 'Read the manual', releases: 'Releases', contribute: 'Contribute',
    license: 'Apache 2.0 license',
    privacy: {
      title: 'Your privacy',
      optIn: 'Help us understand how people find StackRangers. If you accept, we will turn on analytics cookies. The page works normally if you reject.',
      notice: 'Analytics is on to measure how people find this page. We use Google Analytics without Google signals or ads personalization. You can turn it off now.',
      off: 'Analytics is off by your choice. You can turn it on again.',
      unavailable: 'We could not save your preference in this browser. Analytics stays off unless you accept it during this visit.',
      accept: 'Accept analytics', reject: 'Reject analytics', enable: 'Turn on analytics', disable: 'Turn off analytics',
      keep: 'Continue with analytics', keepOff: 'Keep analytics off', details: 'Read the policy',
      policy: 'https://mnzailabs.com/en/privacy-policy', settings: 'Cookie preferences',
    },
  },
  pt: {
    nav: ['Fluxo', 'Instalação', 'Documentação', 'Equipe', 'Skills'], hero: ['Um comando.', 'Um time de revisão.'],
    intro: 'O StackRangers ajuda seu agente de código a planejar, implementar e validar uma funcionalidade. Revisores especialistas conferem o trabalho, e ações sensíveis ficam sob controle humano.',
    cta: 'Começar', source: 'Ver no GitHub', imageAlt: 'Vista em pixel art de uma colina com entrada do formigueiro e oito formigas robóticas trabalhando em dois níveis subterrâneos',
    team: 'Conheça a equipe',
    teamIntro: 'Um agente implementa. Especialistas verificam o trabalho conforme a tarefa. O hook gate-guard controla ações sensíveis.',
    tour: 'Veja o StackRangers em ação',
    watch: 'Assistir ao vídeo',
    tourIntro: 'Um vídeo em pixel art acompanha uma exportação CSV, da ideia à aprovação humana.',
    download: 'Baixar o vídeo',
    skills: 'Explore as skills',
    skillsIntro: 'Selecione uma etapa para entender como o agente principal trabalha e consulte a definição de cada skill.',
    skillStages: 'Skills de metodologia',
    commands: 'Comandos',
    workflow: 'Do pedido à entrega', demo: 'Demonstração interativa', step: 'Próxima etapa', reset: 'Recomeçar',
    stages: ['Especificar', 'Implementar', 'Revisar', 'Validar'],
    request: 'adicionar exportação CSV à página de relatórios',
    logs: [
      ['Definir os critérios de aceite', 'Exportar para CSV com os filtros ativos e preservar o período selecionado.'],
      ['Implementar a funcionalidade', 'O agente principal cria a exportação e escreve testes para filtros e resultados vazios.'],
      ['Revisar e corrigir', 'Um revisor aponta um erro no intervalo de datas. O agente principal corrige e roda as verificações novamente.'],
      ['Aguardar aprovação', 'Os testes passaram. A implantação aguarda autorização humana.'],
    ],
    strengths: [
      ['Revisão independente', 'Especialistas cobrem arquitetura, spec, segurança, código, design, testes, avaliações de IA e padrões do repositório. Eles registram os achados sem editar o código.'],
      ['Controle humano', 'Um hook determinístico verifica ações sensíveis. Mudanças em produção exigem aprovação ou são devolvidas a você, conforme a ferramenta.'],
      ['Histórico do trabalho', 'Os critérios e o progresso ficam na especificação. Uma nova sessão pode retomar o trabalho de onde a anterior parou.'],
    ],
    install: 'Instale o StackRangers', installation: 'Selecione seu agente de código para ver o comando de instalação.',
    requirements: 'Requer Git (no Windows, o Git for Windows) e Python 3.8 ou superior. Abra um terminal na raiz do projeto em que quer usar o StackRangers.',
    shell: 'Terminal', claudeWhere: 'Onde digitar',
    claudeModes: ['Terminal do sistema (PowerShell, Terminal)', 'Chat do Claude Code (já aberto)'],
    claudeSteps: [['No terminal: adicionar o marketplace', 'No terminal: instalar o plugin', 'No terminal: conferir a instalação'],
      ['No chat do Claude Code: adicionar o marketplace', 'No chat do Claude Code: instalar o plugin', 'No chat do Claude Code: conferir a instalação']],
    claudeCheck: 'O esperado é ranger@stackrangers com Scope: user e Status: enabled. Scope: project significa que só vale naquela pasta: instale de novo por aqui.',
    claudeHost: 'Plugins são instalados no Claude Code (o CLI claude ou as extensões para VS Code e JetBrains). O chat do claude.ai não executa estes comandos.',
    adapterSteps: ['Baixar o instalador', 'Instalar neste projeto'],
    claudeChat: 'Depois, abra uma sessão NOVA do Claude Code na pasta do projeto (execute claude nela ou reabra o Claude Code nessa pasta) e digite estes comandos no chat, em ordem.',
    copilotChat: 'Abra a mesma pasta no VS Code. Inicie uma nova sessão do GitHub Copilot Chat com o ambiente Copilot e digite este comando no chat.',
    otherChat: 'Abra o agente na mesma pasta e digite este comando no chat.',
    adapterCheck: 'O instalador termina mostrando os próximos passos para o seu agente. Faça commit dos arquivos criados e do AGENTS.md para o time todo receber.',
    copilotCheck: 'Para conferir: Paleta de Comandos, Chat: Open Customizations, Skills. A ranger-build precisa aparecer.',
    pythonHint: 'Se o comando py estiver indisponível no Windows, use python no segundo comando. Não use python3 no Windows: em geral é o atalho da Microsoft Store.',
    update: 'Já tinha instalado antes? Atualize com claude plugin marketplace update stackrangers e depois claude plugin update ranger@stackrangers.',
    troubleshooting: 'A skill não aparece no autocomplete? Consulte o guia de instalação.',
    example: 'adicionar exportação CSV',
    copy: 'Copiar comando', copied: 'Copiado', copyFailed: 'Selecione o comando para copiar manualmente.',
    manual: 'Leia o manual', releases: 'Versões', contribute: 'Contribua',
    license: 'Licença Apache 2.0',
    privacy: {
      title: 'Sua privacidade',
      optIn: 'Ajude-nos a entender como as pessoas chegam ao StackRangers. Se você aceitar, ativaremos cookies de análise. A página funciona normalmente se você rejeitar.',
      notice: 'A análise está ativa para medir como as pessoas chegam a esta página. Usamos Google Analytics sem sinais do Google nem personalização de anúncios. Você pode desativá-la agora.',
      off: 'A análise está desativada por sua escolha. Você pode ativá-la novamente.',
      unavailable: 'Não foi possível guardar sua preferência neste navegador. A análise fica desligada, a menos que você a aceite nesta visita.',
      accept: 'Aceitar análise', reject: 'Rejeitar análise', enable: 'Ativar análise', disable: 'Desativar análise',
      keep: 'Continuar com análise', keepOff: 'Manter desativada', details: 'Ler a política',
      policy: 'https://mnzailabs.com/politica-de-privacidade', settings: 'Preferências de cookies',
    },
  },
}

function Demo({ t }) {
  const [step, setStep] = useState(0)
  const lastStep = t.stages.length - 1
  return (
    <section className="section" id="workflow">
      <div className="section-heading"><h2>{t.workflow}</h2><span className="eyebrow">{t.demo}</span></div>
      <div className="terminal">
        <div className="terminal-bar"><span className="lights" aria-hidden="true"><i /><i /><i /></span><span>ranger-build</span></div>
        <div className="terminal-body">
          <p className="command"><b aria-hidden="true">$</b> <span>/ranger-build</span> {t.request}</p>
          <div className="steps" aria-label={t.workflow}>
            {t.stages.map((stage, index) => (
              <button key={stage} type="button" aria-pressed={index === step} onClick={() => setStep(index)}>
                <span aria-hidden="true">0{index + 1}</span> {stage}
              </button>
            ))}
          </div>
          <div className="log" aria-live="polite">
            <h3>{t.logs[step][0]}</h3><p>{t.logs[step][1]}</p>
          </div>
          <button className="text-button" type="button" onClick={() => setStep(step === lastStep ? 0 : step + 1)}>
            {step === lastStep ? t.reset : t.step} <span aria-hidden="true">↗</span>
          </button>
        </div>
      </div>
      <div className="strengths">
        {t.strengths.map(([heading, description], i) => (
          <article key={heading}>
            <span className="feature-icon" aria-hidden="true">{['◇', '⊡', '≡'][i]}</span>
            <h3>{heading}</h3><p>{description}</p>
          </article>
        ))}
      </div>
    </section>
  )
}

function InstallCommand({ t, label, command }) {
  const [status, setStatus] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(command)
      setStatus('copied')
    } catch {
      setStatus('copyFailed')
    }
  }

  return (
    <div className="install-code">
      <p className="command-label">{label}</p>
      <pre><code>{command}</code></pre>
      <button className="copy" type="button" onClick={copy}>{t.copy}</button>
      <span className="copy-status" role="status">{status && t[status]}</span>
    </div>
  )
}

function Install({ t }) {
  const [selected, setSelected] = useState(0)
  const [windows, setWindows] = useState(() => /Windows/i.test(navigator.userAgent))
  const [inChat, setInChat] = useState(false)
  const claude = selected === 0
  const installCommands = claude
    ? (inChat
        ? ['/plugin marketplace add mmeneze/stackrangers', '/plugin install ranger@stackrangers', '/plugin']
        : ['claude plugin marketplace add mmeneze/stackrangers', 'claude plugin install ranger@stackrangers', 'claude plugin list'])
    : [
        (windows ? 'curl.exe' : 'curl') + ' -fsSLo install.py ' + installerUrl,
        (windows ? 'py -3' : 'python3') + ' install.py --target ' + targets[selected],
      ]
  const installLabels = claude ? t.claudeSteps[inChat ? 1 : 0] : t.adapterSteps
  const buildCommand = claude ? '/ranger:build' : selected === 2 ? '$ranger-build' : '/ranger-build'

  return (
    <section className="section install" id="install">
      <div><h2>{t.install}</h2><p>{t.installation}</p><p className="requirements">{t.requirements}</p></div>
      <div className="install-panel">
        <div className="platforms" aria-label={t.installation}>
          {platforms.map((platform, index) => (
            <button key={platform} type="button" aria-pressed={selected === index}
              onClick={() => setSelected(index)}>{platform}</button>
          ))}
        </div>
        {claude && (
          <label className="install-shell">
            {t.claudeWhere}
            <select value={inChat ? 'chat' : 'terminal'} onChange={event => setInChat(event.target.value === 'chat')}>
              <option value="terminal">{t.claudeModes[0]}</option>
              <option value="chat">{t.claudeModes[1]}</option>
            </select>
          </label>
        )}
        {!claude && (
          <label className="install-shell">
            {t.shell}
            <select value={windows ? 'windows' : 'unix'} onChange={event => setWindows(event.target.value === 'windows')}>
              <option value="windows">Windows PowerShell</option>
              <option value="unix">macOS / Linux</option>
            </select>
          </label>
        )}
        {installCommands.map((command, index) => (
          <InstallCommand key={command} t={t} label={(index + 1) + '. ' + installLabels[index]} command={command} />
        ))}
        {claude && <p className="requirements">{t.claudeCheck}</p>}
        {claude && <p className="requirements">{t.claudeHost}</p>}
        {!claude && windows && <p className="requirements">{t.pythonHint}</p>}
        <p className="after">{claude ? t.claudeChat : selected === 1 ? t.copilotChat : t.otherChat}</p>
        <ul className="chat-commands">
          {claude && <li><code>/ranger:setup</code></li>}
          <li><code>{buildCommand} {t.example}</code></li>
        </ul>
        {!claude && <p className="after">{selected === 1 ? t.copilotCheck + ' ' : ''}{t.adapterCheck}</p>}
        {claude && <p className="requirements">{t.update}</p>}
        <p className="after"><a href={sourceRoot + 'docs/manual.md#14-troubleshooting'}>{t.troubleshooting}</a></p>
      </div>
    </section>
  )
}

function Team({ t, language }) {
  const titleIndex = language === 'pt' ? 1 : 0
  return (
    <section className="section team" id="team">
      <h2>{t.team}</h2>
      <p className="team-intro">{t.teamIntro}</p>
      <figure>
        <div className="hero-art">
          <img src={art} width="1672" height="941" alt={t.imageAlt} fetchPriority="high" />
        </div>
      </figure>
      <ol className="team-roles">
        {agents.map(({ id, title, description, path }, index) => (
          <li key={id}>
            <span className="team-number" aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>
            <div>
              <h3>{title[titleIndex]}</h3>
              <p>{description[language]}</p>
              <a href={sourceRoot + path}><code>{id}</code> <span aria-hidden="true">↗</span></a>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}

function SkillMap({ t, language }) {
  const [selected, setSelected] = useState(0)
  const titleIndex = language === 'pt' ? 1 : 0
  const textIndex = titleIndex + 1
  function renderSkill(skill, label) {
    return (
      <li key={skill[0]}>
        <h3><a href={sourceRoot + 'claude/skills/' + skill[0] + '/SKILL.md'}><code>{label || skill[0]}</code> <span aria-hidden="true">↗</span></a></h3>
        <p>{skill[textIndex]}</p>
      </li>
    )
  }
  return (
    <section className="section skill-map" id="skills">
      <h2>{t.skills}</h2>
      <p>{t.skillsIntro}</p>
      <div className="map">
        <div className="map-stages" role="group" aria-label={t.skillStages}>
          {skillGroups.map(({ title }, index) => (
            <button key={title[0]} type="button" aria-pressed={selected === index}
              aria-controls="skill-branch" onClick={() => setSelected(index)}>{title[titleIndex]}</button>
          ))}
        </div>
        <div className="map-branch" id="skill-branch" aria-live="polite">
          <ul>{skillGroups[selected].skills.map(skill => renderSkill(skill))}</ul>
        </div>
      </div>
      <details className="map-commands">
        <summary>{t.commands}</summary>
        <ul>{commands.map(skill => renderSkill(skill, '/ranger:' + skill[0]))}</ul>
      </details>
    </section>
  )
}

function Wordmark() {
  return <><span className="brand-emblem" style={{ backgroundImage: 'url("' + brand + '")' }} aria-hidden="true" /><span>StackRangers</span></>
}

function Privacy({ t }) {
  const hostname = window.location.hostname
  const [region] = useState(currentRegion)
  const [choice, setChoice] = useState(() => readConsent())
  const [open, setOpen] = useState(false)
  const enabled = shouldActivate(hostname, region, choice)
  useEffect(() => (enabled ? startAnalytics() : undefined), [enabled])
  useEffect(() => {
    const show = () => setOpen(true)
    window.addEventListener(OPEN_SETTINGS_EVENT, show)
    return () => window.removeEventListener(OPEN_SETTINGS_EVENT, show)
  }, [])
  if (!shouldLoadAnalytics(hostname)) return null
  if (!open && (choice === 'accepted' || choice === 'rejected')) return null
  const choose = next => {
    const stopping = enabled && next === 'rejected'
    if (stopping) {
      window.gtag?.('consent', 'update', { analytics_storage: 'denied' })
      clearAnalyticsCookies()
    }
    saveConsent(next)
    setChoice(next)
    setOpen(false)
    // Reload so the already loaded gtag.js stops for good, as mnzailabs.com does.
    if (stopping) window.location.reload()
  }
  const p = t.privacy
  const notice = region === 'notice' && choice !== 'unavailable'
  const body = choice === 'unavailable' ? p.unavailable : notice && choice === 'rejected' ? p.off : notice ? p.notice : p.optIn
  const acceptLabel = notice ? (choice === 'rejected' ? p.enable : p.keep) : p.accept
  const rejectLabel = notice ? (choice === 'rejected' ? p.keepOff : p.disable) : p.reject
  return (
    <aside className="consent" aria-labelledby="consent-title">
      <h2 id="consent-title">{p.title}</h2>
      <p>{body}</p>
      <div className="consent-actions">
        <button type="button" onClick={() => choose('accepted')}>{acceptLabel}</button>
        <button type="button" onClick={() => choose('rejected')}>{rejectLabel}</button>
        <a href={p.policy}>{p.details}</a>
      </div>
    </aside>
  )
}

function App() {
  const [language, setLanguage] = useState(() => navigator.language.toLowerCase().startsWith('pt') ? 'pt' : 'en')
  const t = translations[language]
  useEffect(() => { document.documentElement.lang = language === 'pt' ? 'pt-BR' : 'en' }, [language])
  return (
    <>
      <header className="header" id="top">
        <div className="shell header-inner">
          <a className="wordmark" href="#top"><Wordmark /></a>
          <nav aria-label={language === 'pt' ? 'Navegação principal' : 'Main navigation'}>
            <a href="#team">{t.nav[3]}</a><a href="#workflow">{t.nav[0]}</a><a href="#skills">{t.nav[4]}</a><a href="#install">{t.nav[1]}</a><a href={repo + '/blob/main/docs/manual.md'}>{t.nav[2]}</a>
          </nav>
          <button className="language" type="button" onClick={() => setLanguage(language === 'pt' ? 'en' : 'pt')}
            aria-label={language === 'pt' ? 'Read in English' : 'Ler em português'}>{language === 'pt' ? 'EN' : 'PT'}</button>
        </div>
      </header>
      <main className="shell">
        <section className="hero" aria-labelledby="hero-title">
          <div className="hero-copy">
            <p className="eyebrow maker">StackRangers <span>by MnzAI Labs</span></p>
            <h1 id="hero-title">{t.hero[0]}<br /><em>{t.hero[1]}</em></h1>
            <p className="intro">{t.intro}</p>
            <div className="actions">
              <a className="primary" href="#install">{t.cta} <span aria-hidden="true">↘</span></a>
              <a className="secondary" href="#video">{t.watch} <span aria-hidden="true">▷</span></a>
              <a className="secondary" href={repo}>{t.source} <span aria-hidden="true">↗</span></a>
            </div>
          </div>
        </section>
        <ul className="hosts" aria-label={language === 'pt' ? 'Ferramentas compatíveis' : 'Supported coding agents'}>
          {platforms.map(platform => <li key={platform}>{platform}</li>)}
        </ul>
        <Team t={t} language={language} />
        <section className="section tour" id="video">
          <h2>{t.tour}</h2>
          <p>{t.tourIntro}</p>
          <video aria-label={t.tour} controls playsInline preload="none" poster={poster} width="1280" height="720">
            <source src={tour} type="video/mp4" />
            <a href={tour} download>{t.download}</a>
          </video>
        </section>
        <Demo t={t} />
        <SkillMap t={t} language={language} />
        <Install t={t} />
      </main>
      <footer className="footer">
        <div className="shell footer-inner">
          <div><a href="#top" className="wordmark"><Wordmark /></a><p>By <a href="https://mnzailabs.com">MnzAI Labs</a></p></div>
          <nav aria-label={language === 'pt' ? 'Links do projeto' : 'Project links'}>
            <a href={repo + '/blob/main/docs/manual.md'}>{t.manual}</a>
            <a href={repo + '/releases'}>{t.releases}</a>
            <a href={repo + '/blob/main/CONTRIBUTING.md'}>{t.contribute}</a>
            <a href={repo + '/blob/main/LICENSE'}>{t.license}</a>
            {shouldLoadAnalytics(window.location.hostname) && <button type="button" className="footer-button" onClick={() => window.dispatchEvent(new Event(OPEN_SETTINGS_EVENT))}>{t.privacy.settings}</button>}
          </nav>
        </div>
      </footer>
      <Privacy t={t} />
    </>
  )
}

createRoot(document.getElementById('root')).render(<App />)
