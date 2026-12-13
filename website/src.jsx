import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { agents, commands, skillGroups } from './field-guide.js'
import './styles.css'

const repo = 'https://github.com/mmeneze/stackrangers'
const art = import.meta.env.BASE_URL + 'engineering-team.webp'
const brand = import.meta.env.BASE_URL + 'brand-reference.webp'
const tour = import.meta.env.BASE_URL + 'stackrangers-tour.mp4'
const poster = import.meta.env.BASE_URL + 'tour-poster.webp'
const sourceRoot = repo + '/blob/main/'
const platforms = ['Claude Code', 'GitHub Copilot', 'Codex', 'Cursor', 'Kiro']
const targets = ['', 'copilot', 'codex', 'cursor', 'kiro']

const translations = {
  en: {
    nav: ['Workflow', 'Install', 'Docs', 'Team', 'Skills'], hero: ['One command.', 'A team of reviewers.'],
    intro: 'StackRangers helps your coding agent plan, build, and verify a feature. Specialized reviewers check the work, and sensitive actions stay under human control.',
    cta: 'Get started', source: 'View on GitHub', imageAlt: 'Pixel-art cutaway of a grassy hill with an anthill entrance and eight robotic ants at work across two underground levels',
    team: 'Meet the team',
    teamIntro: 'One agent builds. Seven specialists check the work as needed. The gate-guard hook controls sensitive actions.',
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
      ['Independent review', 'Seven specialists cover architecture, security, code, design, tests, AI evaluations, and repository standards. They report findings without changing the code.'],
      ['Human control', 'A deterministic hook checks sensitive actions. Deployment and production changes require approval or are handed back to you, depending on the host.'],
      ['A record of the work', 'Acceptance criteria and progress live in the spec, so a new session can pick up where the previous one stopped.'],
    ],
    install: 'Install StackRangers', installation: 'Select your coding agent to get the install command.',
    requirements: 'Requires Git and Python 3.8 or later. Run the installer from the root of your project.',
    after: ['Then run /ranger-setup from your project and start with /ranger-build.', 'After installation, start with'],
    copy: 'Copy command', copied: 'Copied', copyFailed: 'Select the command to copy it manually.',
    manual: 'Read the manual', releases: 'Releases', contribute: 'Contribute',
    license: 'Apache 2.0 license',
  },
  pt: {
    nav: ['Fluxo', 'Instalação', 'Documentação', 'Equipe', 'Skills'], hero: ['Um comando.', 'Um time de revisão.'],
    intro: 'O StackRangers ajuda seu agente de código a planejar, implementar e validar uma funcionalidade. Revisores especialistas conferem o trabalho, e ações sensíveis ficam sob controle humano.',
    cta: 'Começar', source: 'Ver no GitHub', imageAlt: 'Vista em pixel art de uma colina com entrada do formigueiro e oito formigas robóticas trabalhando em dois níveis subterrâneos',
    team: 'Conheça a equipe',
    teamIntro: 'Um agente implementa. Sete especialistas verificam o trabalho conforme a tarefa. O hook gate-guard controla ações sensíveis.',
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
      ['Revisão independente', 'Sete especialistas cobrem arquitetura, segurança, código, design, testes, avaliações de IA e padrões do repositório. Eles registram os achados sem editar o código.'],
      ['Controle humano', 'Um hook determinístico verifica ações sensíveis. Mudanças em produção exigem aprovação ou são devolvidas a você, conforme a ferramenta.'],
      ['Histórico do trabalho', 'Os critérios e o progresso ficam na especificação. Uma nova sessão pode retomar o trabalho de onde a anterior parou.'],
    ],
    install: 'Instale o StackRangers', installation: 'Selecione seu agente de código para ver o comando de instalação.',
    requirements: 'Requer Git e Python 3.8 ou superior. Execute o instalador na raiz do projeto.',
    after: ['Depois, rode /ranger-setup no seu projeto e inicie com /ranger-build.', 'Após a instalação, comece com'],
    copy: 'Copiar comando', copied: 'Copiado', copyFailed: 'Selecione o comando para copiar manualmente.',
    manual: 'Leia o manual', releases: 'Versões', contribute: 'Contribua',
    license: 'Licença Apache 2.0',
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

function Install({ t }) {
  const [selected, setSelected] = useState(0)
  const [status, setStatus] = useState('')
  const command = selected === 0
    ? '/plugin install ranger --marketplace mmeneze/stackrangers'
    : 'curl -fsSLo install.py https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.py\npython3 install.py --target ' + targets[selected]
  async function copy() {
    try {
      await navigator.clipboard.writeText(command)
      setStatus('copied')
    } catch {
      setStatus('copyFailed')
    }
  }
  return (
    <section className="section install" id="install">
      <div><h2>{t.install}</h2><p>{t.installation}</p><p className="requirements">{t.requirements}</p></div>
      <div className="install-panel">
        <div className="platforms" aria-label={t.installation}>
          {platforms.map((platform, index) => (
            <button key={platform} type="button" aria-pressed={selected === index}
              onClick={() => { setSelected(index); setStatus('') }}>{platform}</button>
          ))}
        </div>
        <div className="install-code">
          <pre><code>{command}</code></pre>
          <button className="copy" type="button" onClick={copy}>{t.copy}</button>
        </div>
        <p className="status" role="status">{status && t[status]}</p>
        <p className="after">{selected === 0 ? t.after[0] : <>{t.after[1]} <code>{selected === 2 ? '$ranger-build' : '/ranger-build'}</code>.</>}</p>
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
            <span className="team-number" aria-hidden="true">0{index + 1}</span>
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
  function renderSkill(skill) {
    return (
      <li key={skill[0]}>
        <h3><a href={sourceRoot + 'claude/skills/' + skill[0] + '/SKILL.md'}><code>{skill[0]}</code> <span aria-hidden="true">↗</span></a></h3>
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
          <ul>{skillGroups[selected].skills.map(renderSkill)}</ul>
        </div>
      </div>
      <details className="map-commands">
        <summary>{t.commands}</summary>
        <ul>{commands.map(renderSkill)}</ul>
      </details>
    </section>
  )
}

function Wordmark() {
  return <><span className="brand-emblem" style={{ backgroundImage: 'url("' + brand + '")' }} aria-hidden="true" /><span>StackRangers</span></>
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
          </nav>
        </div>
      </footer>
    </>
  )
}

createRoot(document.getElementById('root')).render(<App />)
