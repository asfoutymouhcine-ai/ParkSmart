const REQUEST_TIMEOUT_MS = 8_000;

type HealthResponse = {
  status: 'ok';
};

export async function getHealthStatus(): Promise<HealthResponse['status']> {
  const apiUrl = process.env.EXPO_PUBLIC_API_URL?.trim().replace(/\/+$/, '');

  if (!apiUrl) {
    throw new Error(
      'EXPO_PUBLIC_API_URL n’est pas configurée. Définissez-la dans mobile/.env avec l’adresse IP locale de votre PC.',
    );
  }

  const healthUrl = `${apiUrl}/health`;
  const startedAt = Date.now();
  console.info(`[API] Starting GET ${healthUrl}`);

  const controller = new AbortController();
  let timedOut = false;
  const timeoutId = setTimeout(() => {
    timedOut = true;
    console.warn(
      `[API] Aborting GET ${healthUrl}: client timeout after ${Date.now() - startedAt}ms.`,
    );
    controller.abort();
  }, REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(healthUrl, { signal: controller.signal });
    console.info(
      `[API] GET ${healthUrl} returned HTTP ${response.status} after ${Date.now() - startedAt}ms.`,
    );

    if (!response.ok) {
      throw new Error(`Le serveur a répondu avec le code HTTP ${response.status}.`);
    }

    const payload: unknown = await response.json();
    if (
      typeof payload !== 'object' ||
      payload === null ||
      !('status' in payload) ||
      payload.status !== 'ok'
    ) {
      throw new Error('La réponse du serveur est invalide.');
    }

    return payload.status;
  } catch (error) {
    const durationMs = Date.now() - startedAt;
    const cause = timedOut
      ? `client timeout after ${REQUEST_TIMEOUT_MS}ms`
      : controller.signal.aborted
        ? 'AbortController signal was aborted before the timeout'
        : error instanceof Error
          ? `${error.name}: ${error.message}`
          : String(error);
    console.warn(`[API] GET ${healthUrl} failed after ${durationMs}ms; cause: ${cause}.`, error);
    if (error instanceof Error && error.name === 'AbortError') {
      throw new Error('Le serveur ne répond pas après 8 secondes. Vérifiez son état et le réseau.');
    }
    if (error instanceof TypeError) {
      throw new Error(
        'Impossible de joindre le serveur. Vérifiez l’adresse IP, le Wi-Fi et le pare-feu Windows.',
      );
    }
    throw error;
  } finally {
    clearTimeout(timeoutId);
  }
}
