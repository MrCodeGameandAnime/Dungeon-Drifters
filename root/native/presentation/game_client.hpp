#pragma once

#include <string>
#include "json.hpp"

class GameClient {
public:
    using Json = nlohmann::json;
    ~GameClient();
    bool open(const std::string &package, void *stack_top);
    bool request(Json command, Json &response);
    const std::string &error() const { return error_; }
    void close();

private:
    int next_id_ = 1;
    bool opened_ = false, faulted_ = false;
    std::string error_;
};
