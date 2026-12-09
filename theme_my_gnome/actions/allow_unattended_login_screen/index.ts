import type { LoginScreenHelper } from '../../environment/index.js';

/** Where the permission is remembered. */
export interface UnattendedPermission {
    loginScreenUnattended(): boolean;
    setLoginScreenUnattended(allowed: boolean): void;
}

/**
 * Lets the login screen be updated without asking for the password each time, after one administrator password; or
 * takes that permission back.
 */
export class AllowUnattendedLoginScreen {
    constructor(private readonly helper: LoginScreenHelper, private readonly permission: UnattendedPermission) {}

    isAllowed(): boolean {
        return this.permission.loginScreenUnattended();
    }

    /** The permission now in force. */
    execute(allowed: boolean): boolean {
        if (allowed)
            this.helper.authorize();
        else
            this.helper.revoke();
        this.permission.setLoginScreenUnattended(allowed);
        return allowed;
    }
}
