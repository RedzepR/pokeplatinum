#ifndef POKEPLATINUM_CONTEXT_MENU_H
#define POKEPLATINUM_CONTEXT_MENU_H

#include "applications/party_menu/defs.h"

enum PartyMenuActionID {
    ACTION_SWITCH = 0,
    ACTION_SUMMARY,
    ACTION_ITEM,
    ACTION_ITEM_GIVE,
    ACTION_ITEM_TAKE,
    ACTION_MAIL,
    ACTION_MAIL_READ,
    ACTION_MAIL_TAKE,
    ACTION_BALL_SEAL,
    ACTION_CANCEL,
    ACTION_CANCEL_2,
    ACTION_CHOOSE,
    ACTION_ELIGIBILITY,
    ACTION_CLEANUP,
    ACTION_SET_CAPSULE,
    ACTION_CLEANUP_2,
    ACTION_CUT,
    ACTION_FLY,
    ACTION_SURF,
    ACTION_STRENGTH,
    ACTION_DEFOG,
    ACTION_ROCK_SMASH,
    ACTION_WATERFALL,
    ACTION_ROCK_CLIMB,
    ACTION_FLASH,
    ACTION_TELEPORT,
    ACTION_DIG,
    ACTION_SWEET_SCENT,
    ACTION_CHATTER,
    ACTION_MILK_DRINK,
    ACTION_SOFTBOILED,
    ACTION_CANCEL_3,

    ACTION_REMEMBER_MOVE,

    ACTION_MAX,
};

typedef void (*PartyMenuAction)(PartyMenuApplication *application, int *partyMenuState);

u32 PartyMenu_GetAction(u8 action);
void PartyMenu_ClearContextWindow(PartyMenuApplication *application);

void PartyMenu_ResetCursor(PartyMenuApplication *application);
void PartyMenu_PrepareSwitch(PartyMenuApplication *application);
BOOL PartyMenu_DoSwitch(PartyMenuApplication *application);

enum PartyMenuState PartyMenu_ChangeForm(PartyMenuApplication *application);
enum PartyMenuState PartyMenu_SetBallCapsule(PartyMenuApplication *application);
enum PartyMenuState PartyMenu_WaitABPress(PartyMenuApplication *application);
enum PartyMenuState PartyMenu_WaitABPress2(PartyMenuApplication *application);
enum PartyMenuState PartyMenu_WaitABPressChooseMons(PartyMenuApplication *application);
enum PartyMenuState PartyMenuCB_DetachBallSeal_Clear(PartyMenuApplication *application);
enum PartyMenuState PartyMenu_WaitForPrinter(PartyMenuApplication *application);
enum PartyMenuState PartyMenu_WaitForPrinterThenFormChange(PartyMenuApplication *application);
enum PartyMenuState PartyMenuCB_DetachBallSeal_Cancel(PartyMenuApplication *application);

#endif // POKEPLATINUM_CONTEXT_MENU_H
