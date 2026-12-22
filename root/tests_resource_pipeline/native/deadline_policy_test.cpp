// Synthetic resource pipeline policy contract.
#include "deadline_schedule.hpp"
#include <limits>
#include <iostream>

int main() {
    using namespace deadline_schedule;
    const double inf = std::numeric_limits<double>::infinity();
    std::vector<Need> needs{{"late",1,1540,10,10},{"b",0,0,2,10},{"a",0,0,2,10},
                            {"spec",2,inf,1,10},{"slow",1,1540,20,10}};
    rank(needs, 100);
    if (needs[0].key != "a" || needs[1].key != "b" || needs[2].key != "slow" ||
        needs[3].key != "late" || needs[4].key != "spec" ||
        !admit(0,1,80,20,100) || admit(2,1,80,20,100) || admit(0,2,0,1,100) ||
        admit(0,0,81,20,100) || admit(0,0,0,101,100)) return 1;
    std::cout << "DD_R3|DEADLINE_POLICY|PASS\n";
}
