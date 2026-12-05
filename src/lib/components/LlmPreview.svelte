<script lang="ts">
  import type { LlmLocale } from '$lib/llm/i18n/runtime';
  import LlmWorkspaceFrame from './LlmWorkspaceFrame.svelte';
  import LlmLanding from './LlmLanding.svelte';
  export let locale: LlmLocale;
</script>
<LlmWorkspaceFrame {locale}><LlmLanding {locale} /></LlmWorkspaceFrame>
