export interface LoginInput {
  username: string;
  identifier: string; // email ou téléphone
  password: string;
  adminPassword?: string;
}
