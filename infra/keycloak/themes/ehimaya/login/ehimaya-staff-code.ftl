<#-- e-Himaya (Yamen 2026-12-07): the second factor by a code sent to the member, by e-mail or by SMS (providers
     ehimaya-email-code and ehimaya-sms-code), next to the authenticator app. Built on keycloak.v2's login-otp.ftl;
     «Try another way» (the template's own link) goes back to the choice of the way. -->
<#import "template.ftl" as layout>
<#import "field.ftl" as field>
<#import "buttons.ftl" as buttons>
<@layout.registrationLayout displayMessage=!messagesPerField.existsError('otp'); section>
<!-- template: ehimaya-staff-code.ftl -->

    <#if section="header">
        ${msg("ehimayaCodeTitle-" + ehimayaCode.channel)}
    <#elseif section="form">
        <#if ehimayaCode.simulated>
            <#-- SIMULATION: the message went to a development gateway (mailpit, notify-sim). -->
            <p class="ehimaya-sim" role="note"><span class="ehimaya-sim__badge">[SIM]</span> ${msg("ehimayaCodeSimulated")}</p>
        </#if>
        <#if ehimayaCode.codeField>
            <#if ehimayaCode.to?has_content>
                <p class="${properties.kcFormHelperTextClass!}" id="ehimaya-code-to">${msg("ehimayaCodeSentTo-" + ehimayaCode.channel, ehimayaCode.to)}</p>
            </#if>
            <form id="kc-otp-login-form" class="${properties.kcFormClass!}" onsubmit="login.disabled = true; return true;" action="${url.loginAction}" method="post">
                <@field.input name="otp" label=msg("ehimayaCodeLabel") autocomplete="one-time-code" fieldName="otp" autofocus=true />
                <@buttons.loginButton />
            </form>
        </#if>
        <form id="ehimaya-code-resend" action="${url.loginAction}" method="post">
            <input type="hidden" name="resend" value="1"/>
            <@buttons.actionGroup>
                <@buttons.button id="ehimaya-resend" name="resend" type="secondary" label="ehimayaCodeResend" />
            </@buttons.actionGroup>
            <p class="${properties.kcFormHelperTextClass!}">${msg("ehimayaCodeResendHelp", ehimayaCode.resendAfter?c)}</p>
        </form>
    </#if>
</@layout.registrationLayout>
