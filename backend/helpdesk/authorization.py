from dataclasses import dataclass
ADMIN_ONLY_TOOLS = set()

@dataclass
class UserContext:
    employee_id: str
    role: str # employee, manager, or it_admin

def authorize(user, tool_name, args, tool_params):
    ''' Return (args, error). Only IT admins may act on another employee.'''
    args = dict(args or {})
    if tool_name in ADMIN_ONLY_TOOLS and user.role != 'it_admin':
        return args, 'This action requires an IT admin.'
    if 'employee_id' in tool_params:
        requested = args.get('employee_id')
        if user.role != 'it_admin':
            if requested and requested != user.employee_id:
                return args, 'You are not allowed to act on behald of another employee'
            args['employee_id'] = user.employee_id
        elif not requested:
            args['employee_id'] = user.employee_id
    return args, None
