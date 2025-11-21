/**
 * Auth0 Action snippet: add profile fields to access tokens as custom claims.
 *
 * Configure as a Post-Login Action for your tenant.
 * Replace the namespace below if desired.
 */

const NAMESPACE = "https://nettle.app";

exports.onExecutePostLogin = async (event, api) => {
  const { user } = event;
  if (!user) {
    return;
  }
  if (user.email) {
    api.accessToken.setCustomClaim(`${NAMESPACE}/email`, user.email);
  }
  if (user.name) {
    api.accessToken.setCustomClaim(`${NAMESPACE}/name`, user.name);
  }
  if (user.picture) {
    api.accessToken.setCustomClaim(`${NAMESPACE}/picture`, user.picture);
  }
};
