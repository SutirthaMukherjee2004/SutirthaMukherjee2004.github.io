import { siteUrl } from './paths.js';

export function apiUrl(name) {
  return siteUrl('api/v1/' + name + '.json');
}

export async function getJSON(name) {
  const response = await fetch(apiUrl(name));
  if (!response.ok) throw new Error('API ' + name + ': HTTP ' + response.status);
  return response.json();
}
