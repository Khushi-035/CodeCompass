import Link from 'next/link';
import { ThemeToggle } from '@/components/shared/theme-toggle';
import {
  ArrowDown,
  ArrowRight,
  BookOpenText,
  Braces,
  GitBranch,
  Layers3,
  Search,
  ShieldCheck,
  Sparkles,
  Workflow,
} from 'lucide-react';

const capabilities = [
  {
    icon: GitBranch,
    title: 'Bring a repository',
    description: 'Connect a Git repository and keep its source, branches, and indexing status together in one workspace.',
    number: '01',
  },
  {
    icon: Search,
    title: 'Explore the codebase',
    description: 'Browse files, search for symbols, and build context before asking questions about unfamiliar code.',
    number: '02',
  },
  {
    icon: Sparkles,
    title: 'Ask grounded questions',
    description: 'Use repository context to get answers with relevant code references, then review suggested changes in the studio.',
    number: '03',
  },
];

const highlights = [
  { icon: Braces, label: 'Repository-aware chat' },
  { icon: Layers3, label: 'Code exploration studio' },
  { icon: Workflow, label: 'Background indexing' },
  { icon: ShieldCheck, label: 'Self-hosted AI stack' },
];

export default function Home() {
  return (
    <main className="relative min-h-screen overflow-hidden bg-background text-foreground">
      <div className="pointer-events-none absolute inset-0 opacity-60 [background-image:linear-gradient(to_right,hsl(var(--border)/.28)_1px,transparent_1px),linear-gradient(to_bottom,hsl(var(--border)/.28)_1px,transparent_1px)] [background-size:52px_52px] [mask-image:linear-gradient(to_bottom,black,transparent_78%)]" />
      <div className="pointer-events-none absolute -top-48 left-1/2 h-[34rem] w-[44rem] -translate-x-1/2 rounded-full bg-primary/15 blur-[130px]" />

      <header className="relative z-10 mx-auto flex h-20 max-w-7xl items-center justify-between px-5 sm:px-8">
        <Link href="/" className="flex items-center gap-3" aria-label="CodeCompass home">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-primary/20 bg-primary/10 text-primary shadow-sm">
            <BookOpenText className="h-5 w-5" />
          </span>
          <span>
            <span className="block text-base font-bold tracking-tight">CodeCompass</span>
            <span className="block text-[10px] font-semibold uppercase tracking-[0.22em] text-muted-foreground">Codebase intelligence</span>
          </span>
        </Link>
        <nav className="flex items-center gap-2 sm:gap-3">
          <ThemeToggle />
          <a href="#workflow" className="hidden rounded-lg px-3 py-2 text-sm text-muted-foreground transition hover:text-foreground sm:inline-flex">How it works</a>
          <Link href="/login" className="rounded-lg border border-border bg-card/70 px-4 py-2 text-sm font-semibold transition hover:border-primary/40 hover:bg-card">Sign in <ArrowRight className="ml-1 inline h-3.5 w-3.5" /></Link>
        </nav>
      </header>

      <section className="relative z-10 mx-auto grid max-w-7xl items-center gap-14 px-5 pb-24 pt-16 sm:px-8 lg:grid-cols-[1.05fr_.95fr] lg:gap-10 lg:pb-32 lg:pt-24">
        <div className="max-w-2xl [&>*]:animate-fade-up [&>*:nth-child(2)]:[animation-delay:80ms]! [&>*:nth-child(3)]:[animation-delay:160ms]! [&>*:nth-child(4)]:[animation-delay:240ms]! [&>*:nth-child(5)]:[animation-delay:320ms]!">
          <div className="mb-7 inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/[0.07] px-3.5 py-1.5 text-xs font-semibold text-primary">
            <span className="h-1.5 w-1.5 rounded-full bg-primary shadow-[0_0_10px_hsl(var(--primary)/.8)]" />
            An AI workspace for understanding software
          </div>
          <h1 className="font-display text-5xl font-semibold leading-[1.06] tracking-[-0.045em] sm:text-6xl lg:text-7xl">
            Get to know any codebase. <span className="bg-gradient-to-r from-primary via-cyan-600 to-indigo-500 bg-clip-text text-transparent">Move with confidence.</span>
          </h1>
          <p className="mt-7 max-w-xl text-base leading-7 text-muted-foreground sm:text-lg sm:leading-8">
            CodeCompass brings repository indexing, code exploration, and context-aware AI into one developer workspace. Understand the structure first, then ask better questions and review changes with the code in view.
          </p>
          <div className="mt-9 flex flex-col gap-3 sm:flex-row">
            <Link href="/register" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-primary px-5 text-sm font-semibold text-primary-foreground shadow-lg shadow-primary/20 transition hover:-translate-y-0.5 hover:shadow-xl">
              Open your workspace <ArrowRight className="h-4 w-4" />
            </Link>
            <a href="#workflow" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-border bg-card/70 px-5 text-sm font-semibold transition hover:bg-card">
              See how it works <ArrowDown className="h-4 w-4" />
            </a>
          </div>
          <p className="mt-4 text-xs text-muted-foreground">A full-stack project with a Next.js client, FastAPI services, and a local-first AI runtime.</p>
        </div>

        <div className="relative mx-auto w-full max-w-xl animate-fade-up [animation-delay:200ms]! lg:ml-auto">
          <div className="absolute -inset-5 rounded-[2rem] bg-gradient-to-br from-primary/15 via-transparent to-indigo-500/15 blur-2xl" />
          <div className="relative overflow-hidden rounded-2xl border border-border/80 bg-card/90 shadow-2xl shadow-foreground/[0.08] backdrop-blur-xl">
            <div className="flex items-center justify-between border-b border-border/70 px-5 py-4">
              <div className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-rose-400" /><span className="h-2.5 w-2.5 rounded-full bg-amber-400" /><span className="h-2.5 w-2.5 rounded-full bg-emerald-400" /></div>
              <span className="font-mono text-[11px] text-muted-foreground">workspace / codebase-chat</span>
              <span className="h-2 w-2 rounded-full bg-primary" />
            </div>
            <div className="grid min-h-[350px] grid-cols-[150px_1fr] sm:grid-cols-[180px_1fr]">
              <aside className="border-r border-border/70 bg-muted/30 p-4">
                <p className="mb-3 text-[10px] font-bold uppercase tracking-[.18em] text-muted-foreground">Explorer</p>
                <div className="space-y-2 font-mono text-[11px] text-muted-foreground">
                  <p className="text-foreground">⌄  src</p><p className="pl-3">⌄  app</p><p className="pl-6 text-primary">◈  api</p><p className="pl-6">◈  dashboard</p><p>⌄  services</p><p className="pl-3">◈  indexing.py</p><p className="pl-3">◈  chat.py</p><p>◇  README.md</p>
                </div>
                <div className="mt-8 rounded-lg border border-primary/15 bg-primary/[0.06] p-3">
                  <p className="text-[10px] font-semibold text-primary">INDEX STATUS</p><p className="mt-1 text-xs font-medium">Repository ready</p><p className="mt-1 text-[10px] text-muted-foreground">Search and chat enabled</p>
                </div>
              </aside>
              <div className="flex flex-col p-4 sm:p-5">
                <div className="mb-6 flex items-center gap-2 border-b border-border/60 pb-3 text-xs text-muted-foreground"><Braces className="h-3.5 w-3.5 text-primary" /> src/services/indexing.py <span className="ml-auto font-mono text-[10px]">Python</span></div>
                <div className="space-y-2 font-mono text-[10px] leading-5 sm:text-xs">
                  <p><span className="text-violet-500">async def</span> <span className="text-primary">index_repository</span>(repo):</p>
                  <p className="pl-4 text-muted-foreground">&#35; Build a searchable map of the codebase</p>
                  <p className="pl-4"><span className="text-violet-500">for</span> file <span className="text-violet-500">in</span> repo.files:</p>
                  <p className="pl-8">chunks = split_source(file)</p>
                  <p className="pl-8">vectors = <span className="text-primary">await</span> embed(chunks)</p>
                  <p className="pl-8"><span className="text-violet-500">await</span> store.searchable(chunks, vectors)</p>
                  <p className="pl-4"><span className="text-violet-500">return</span> repo.summary</p>
                </div>
                <div className="mt-auto pt-7">
                  <div className="ml-auto max-w-[90%] rounded-xl rounded-br-sm bg-primary px-4 py-3 text-xs leading-5 text-primary-foreground">How does repository indexing work?</div>
                  <div className="mt-3 max-w-[95%] rounded-xl rounded-bl-sm border border-border bg-muted/40 px-4 py-3 text-xs leading-5"><span className="mb-1 flex items-center gap-1.5 font-semibold text-primary"><Sparkles className="h-3 w-3" /> CodeCompass</span>It chunks source files, creates embeddings, then stores searchable context for follow-up questions.</div>
                </div>
              </div>
            </div>
            <div className="flex items-center justify-between border-t border-border/70 bg-muted/20 px-5 py-2.5 text-[10px] text-muted-foreground"><span>Repository context attached</span><span className="font-mono">local AI · API · vector search</span></div>
          </div>
          <div className="absolute -bottom-5 -left-5 hidden animate-float items-center gap-3 rounded-xl border border-border bg-card px-4 py-3 shadow-lg sm:flex"><span className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-500/10 text-emerald-600"><ShieldCheck className="h-4 w-4" /></span><span><span className="block text-xs font-semibold">Built for your code</span><span className="block text-[10px] text-muted-foreground">Context stays in the workflow</span></span></div>
        </div>
      </section>

      <section className="relative z-10 border-y border-border/70 bg-card/40">
        <div className="mx-auto grid max-w-7xl grid-cols-2 gap-y-5 px-5 py-7 sm:grid-cols-4 sm:px-8">
          {highlights.map(({ icon: Icon, label }) => <div key={label} className="flex items-center justify-center gap-2.5 text-xs font-medium text-muted-foreground sm:text-sm"><Icon className="h-4 w-4 text-primary" />{label}</div>)}
        </div>
      </section>

      <section id="workflow" className="relative z-10 mx-auto max-w-7xl px-5 py-24 sm:px-8 lg:py-32">
        <div className="mx-auto mb-14 max-w-2xl text-center">
          <p className="text-xs font-bold uppercase tracking-[.2em] text-primary">One connected workflow</p>
          <h2 className="mt-4 font-display text-3xl font-semibold tracking-tight sm:text-4xl">From unfamiliar repo to useful answers</h2>
          <p className="mt-4 text-sm leading-6 text-muted-foreground sm:text-base">A practical flow that combines standard developer tools with AI grounded in the project you are exploring.</p>
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          {capabilities.map(({ icon: Icon, title, description, number }, index) => <article key={number} style={{ animationDelay: `${index * 90}ms` }} className="animate-fade-up group rounded-2xl border border-border bg-card/65 p-6 transition hover:-translate-y-1 hover:border-primary/35 hover:shadow-xl hover:shadow-primary/[0.06] sm:p-7"><div className="flex items-center justify-between"><span className="flex h-11 w-11 items-center justify-center rounded-xl bg-primary/10 text-primary transition group-hover:bg-primary group-hover:text-primary-foreground"><Icon className="h-5 w-5" /></span><span className="font-mono text-xs text-muted-foreground/60">{number}</span></div><h3 className="mt-6 text-lg font-semibold">{title}</h3><p className="mt-2 text-sm leading-6 text-muted-foreground">{description}</p></article>)}
        </div>
      </section>

      <footer className="relative z-10 border-t border-border/70 bg-card/30">
        <div className="mx-auto flex max-w-7xl flex-col gap-5 px-5 py-8 text-sm sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <div><p className="font-semibold">CodeCompass</p><p className="mt-1 text-xs text-muted-foreground">A full-stack codebase intelligence project.</p></div>
          <div className="flex items-center gap-5 text-xs text-muted-foreground"><a href="#workflow" className="transition hover:text-foreground">Workflow</a><Link href="/login" className="transition hover:text-foreground">Sign in</Link><Link href="/register" className="inline-flex items-center gap-1 font-semibold text-primary">Get started <ArrowRight className="h-3 w-3" /></Link></div>
        </div>
      </footer>
    </main>
  );
}
