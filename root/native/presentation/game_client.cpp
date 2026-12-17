#include "game_client.hpp"
#include "dd_vm.h"

#include <vector>

GameClient::~GameClient() { close(); }

bool GameClient::open(const std::string &package, void *stack_top) {
    if (opened_) return false;
    opened_ = dd_vm_open(package.c_str(), stack_top, 32 * 1024 * 1024) != 0;
    if (!opened_) error_ = "Could not initialize the game runtime.";
    return opened_;
}

bool GameClient::request(Json command, Json &response) {
    if (!opened_ || faulted_) return false;
    command["version"] = 1;
    command["id"] = next_id_;
    std::string wire = command.dump();
    if (dd_vm_game_request(wire.data(), wire.size()) != DD_VM_OK) {
        faulted_ = true;
        error_ = "The game runtime stopped responding. Restart before retrying.";
        return false;
    }
    ++next_id_;
    size_t needed = 0;
    if (dd_vm_read(nullptr, 0, &needed) != DD_VM_NEED_SPACE || needed > 16 * 1024 * 1024) {
        faulted_ = true;
        error_ = "The game response could not be read. Do not repeat the action.";
        return false;
    }
    std::vector<char> buffer(needed + 1);
    if (dd_vm_read(buffer.data(), buffer.size(), &needed) != DD_VM_OK) {
        faulted_ = true;
        error_ = "The game response could not be copied. Do not repeat the action.";
        return false;
    }
    try { response = Json::parse(buffer.data(), buffer.data() + needed); }
    catch (const Json::exception &) {
        faulted_ = true;
        error_ = "The game returned an invalid response. Restart before retrying.";
        return false;
    }
    return true;
}

void GameClient::close() {
    if (opened_) dd_vm_close();
    opened_ = false;
    faulted_ = false;
    next_id_ = 1;
}
