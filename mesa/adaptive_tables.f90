! Pieces of run_star_extras for adaptive low-temperature opacity tables (MESA r24.08.1).
! They are the parts of the thesis setup (tpagb-lowT-opacity, mesa/atop_adaptive) that ask
! for new tables; paste them into your own run_star_extras.f90. Switched on with
! x_logical_ctrl(3) = .true. in the controls of the TP-AGB inlist. 'use chem_def' is needed
! in the module header for write_surface_abundance.
!
! 1. Module variables (after 'implicit none')

      
      
      integer, parameter :: stability_window_size = 200
      real(dp), parameter :: relative_threshold = 0.02d0
      real(dp), save :: last_compiled_co = -1.0d0
      real(dp), save :: co_history(stability_window_size) = 0.0d0
      integer, save :: model_history(stability_window_size) = 0
      real(dp), save :: age_history(stability_window_size) = 0.0d0
      integer, save :: history_pointer = 0
      integer, save :: models_in_buffer = 0




! 2. In extras_startup: read or reset the C/O of the tables in use

         if (s% x_logical_ctrl(3)) then
            ! make sure LOGS/ exists before any file is opened in it
            call execute_command_line('mkdir -p LOGS', wait=.true.)

            if (.not. restart) then
               ! Initialize last_compiled_co file for a fresh run
               open(newunit=unit_file, file='LOGS/last_compiled_co.txt', status='replace', action='write', iostat=ios)
               if (ios /= 0) then
                  write(*,*) 'ERROR: cannot create LOGS/last_compiled_co.txt'
                  ierr = -1
                  return
               end if
               write(unit_file, '(ES24.16)') -1.0d0
               close(unit_file)
               last_compiled_co = -1.0d0
               
               co_history(:) = 0.0d0
               model_history(:) = 0
               age_history(:) = 0.0d0
               history_pointer = 0
               models_in_buffer = 0
               
            else
               last_compiled_co = -1.0d0
               open(newunit=unit_file, file='LOGS/last_compiled_co.txt', status='old', action='read', iostat=ios)
               if (ios == 0) then
                  read(unit_file, *, iostat=ios) last_compiled_co
                  if (ios /= 0) last_compiled_co = -1.0d0
                  close(unit_file)
               end if
               !co_history(:) = 0.0d0
               !model_history(:) = 0
               !age_history(:) = 0.0d0
               !history_pointer = 0
               !models_in_buffer = 0
            end if
         end if

! 3. At the end of extras_finish_step: the trigger. The variables it uses are declared
!    at the top of that function:
!    integer :: id_c12, id_c13, id_c14, id_o16, id_o17, id_o18
!    integer :: idx_c12, idx_c13, idx_c14, idx_o16, idx_o17, idx_o18, unit_log, unit_flag, ios
!    real(dp) :: current_co, surf_c, surf_o, co_min, co_max, co_mean, fractional_change
!    logical :: is_stable, should_trigger
!    integer :: oldest_ptr, rollback_target_model, logged_model_num
!    real(dp) :: logged_star_age

        ! ----------------------------------------------
         ! ADAPTIVE OPACITY TABLE GENERATION GATEWAY
         ! ---------------------------------------------
         if (s% x_logical_ctrl(3)) then
            id_c12 = get_nuclide_index('c12')
            id_c13 = get_nuclide_index('c13')
            id_c14 = get_nuclide_index('c14')
            id_o16 = get_nuclide_index('o16')
            id_o17 = get_nuclide_index('o17')
            id_o18 = get_nuclide_index('o18')
            
            idx_c12 = 0; idx_c13 = 0; idx_c14 = 0
            idx_o16 = 0; idx_o17 = 0; idx_o18 = 0
            
            if (id_c12 > 0) idx_c12 = s% net_iso(id_c12)
            if (id_c13 > 0) idx_c13 = s% net_iso(id_c13)
            if (id_c14 > 0) idx_c14 = s% net_iso(id_c14)
            if (id_o16 > 0) idx_o16 = s% net_iso(id_o16)
            if (id_o17 > 0) idx_o17 = s% net_iso(id_o17)
            if (id_o18 > 0) idx_o18 = s% net_iso(id_o18)
            
            surf_c = 0.0d0
            if (idx_c12 > 0) surf_c = surf_c + (s% xa(idx_c12, 1) / 12.0d0)
            if (idx_c13 > 0) surf_c = surf_c + (s% xa(idx_c13, 1) / 13.0d0)
            if (idx_c14 > 0) surf_c = surf_c + (s% xa(idx_c14, 1) / 14.0d0)
            
            surf_o = 0.0d0
            if (idx_o16 > 0) surf_o = surf_o + (s% xa(idx_o16, 1) / 16.0d0)
            if (idx_o17 > 0) surf_o = surf_o + (s% xa(idx_o17, 1) / 17.0d0)
            if (idx_o18 > 0) surf_o = surf_o + (s% xa(idx_o18, 1) / 18.0d0)
            
            if (surf_o > 0.0d0) then
               current_co = surf_c / surf_o
            else
               current_co = 0.0d0
            endif
            
            history_pointer = mod(history_pointer, stability_window_size) + 1
            co_history(history_pointer) = current_co
            model_history(history_pointer) = s% model_number
            age_history(history_pointer) = s% star_age
            
            if (models_in_buffer < stability_window_size) then
               models_in_buffer = models_in_buffer + 1
            endif
            
            if (models_in_buffer >= stability_window_size) then
               co_min = MINVAL(co_history)
               co_max = MAXVAL(co_history)
               co_mean = SUM(co_history) / real(stability_window_size, dp)
               
               is_stable = ((co_max - co_min) < 0.005d0)
              
               fractional_change = (co_mean - last_compiled_co) / abs(last_compiled_co)
               should_trigger = (fractional_change > relative_threshold)
          
               
               
               if (is_stable .and. should_trigger) then
               
                  oldest_ptr = mod(history_pointer, stability_window_size) + 1
                  rollback_target_model = model_history(oldest_ptr)

                  logged_model_num = rollback_target_model
                  logged_star_age = age_history(oldest_ptr)
                  
                  write(*,*) ' '
                  write(*,*) '==================================================='
                  write(*,*) 'STABLE C/O STATE DETECTED ACROSS WINDOW.'
                  write(*,*) 'Previous Compiled C/O:  ', last_compiled_co
                  write(*,*) 'New Stabilized C/O:     ', co_mean
                  write(*,*) 'Rolling back by models: ', stability_window_size
                  write(*,*) 'Re-synthesizing low-T opacity grids...'
                  write(*,*) '==================================================='
                  
                  open(newunit=unit_log, file='LOGS/opacity_trigger_log.txt', position='append', status='old', iostat=ios)
                  if (ios /= 0) then
                     open(newunit=unit_log, file='LOGS/opacity_trigger_log.txt', status='replace', action='write')
                  endif
                  
                  write(unit_log, '(I10, 1x, E24.16, 1x, F8.4, 1x, F8.4)') &
                     logged_model_num, logged_star_age, last_compiled_co, co_mean
                  close(unit_log)
                  
                  call write_surface_abundance(id, ierr)
                  
                  if (ierr == 0) then
                     last_compiled_co = co_mean
                     co_history(:) = co_mean
                     
                     open(newunit=unit_flag, file='LOGS/opacity_trigger_active.flag', status='replace', action='write')
                        write(unit_flag, *) 'TRIGGERED'
                     close(unit_flag)
                     
                     s% termination_code = t_xtra1
                     termination_code_str(t_xtra1) = 'OPACITY_REBUILD_TRIGGERED'
                     extras_finish_step = terminate
                     
                  else
                     write(*,*) 'WARNING: Opacity code execution failed!'
                  endif
               endif
            endif
         endif

! 4. Writes the surface composition for update-opacities

      subroutine write_surface_abundance(id, ierr)
         integer, intent(in) :: id
         integer, intent(out) :: ierr
         integer :: unit_out, ios, j, chem_idx
         type (star_info), pointer :: s

         ierr = 0
         call star_ptr(id, s, ierr)
         if (ierr /= 0) return

         ! Open surface composition file for Python to read
         open(newunit=unit_out, file='src/surface_composition.txt', status='replace', action='write', iostat=ios)
         if (ios /= 0) then
            write(*,*) 'Error: Cannot write src/surface_composition.txt!'
            ierr = -1
            return
         end if

         ! Write surface metallicity and initial metallicity headers
         write(unit_out, '(A,1x,ES24.16)') '# Z_zone', s% Z(1)
         write(unit_out, '(A,1x,ES24.16)') '# Z_init', s% initial_z

         ! Loop over active network species in the outermost zone (j = 1)
         do j = 1, s% species
            chem_idx = s% chem_id(j)
            if (chem_idx > 0) then
               write(unit_out, '(A,1x,ES24.16)') TRIM(chem_isos% name(chem_idx)), s% xa(j, 1)
            end if
         end do

         close(unit_out)
         write(*,*) 'Successfully wrote surface composition and initial Z to src/surface_composition.txt'
      end subroutine write_surface_abundance
